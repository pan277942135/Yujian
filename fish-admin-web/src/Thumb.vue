<script lang="ts">
const queue: Array<() => void> = [];
let active = 0;
function pump() {
  while (active < 3 && queue.length) queue.shift()!();
}
const shared = new Map<
  string,
  { promise: Promise<string>; users: number; abort: AbortController }
>();
function load(url: string) {
  const hit = shared.get(url);
  if (hit) {
    hit.users++;
    return hit;
  }
  const abort = new AbortController();
  const promise = new Promise<string>((resolve, reject) => {
    queue.push(() => {
      if (abort.signal.aborted) return reject();
      active++;
      fetch(url, { signal: abort.signal })
        .then(async (r) => {
          if (!r.ok) throw Error(r.status === 403 ? "访问拒绝" : "加载失败");
          const b = await r.blob();
          const img = await createImageBitmap(b);
          img.close();
          return URL.createObjectURL(b);
        })
        .then(resolve, reject)
        .finally(() => {
          active--;
          pump();
        });
    });
    pump();
  });
  const entry = { promise, users: 1, abort };
  shared.set(url, entry);
  return entry;
}
</script>
<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
const props = defineProps<{ url: string; title: string }>();
const emit = defineEmits<{ error: [string] }>();
const box = ref<HTMLElement>(),
  src = ref(""),
  error = ref("");
let observer: IntersectionObserver, entry: ReturnType<typeof load> | undefined;
function release() {
  if (entry && !--entry.users) {
    entry.abort.abort();
    shared.delete(props.url);
    entry.promise.then(URL.revokeObjectURL, () => {});
  }
  entry = undefined;
  src.value = "";
}
async function start() {
  release();
  error.value = "";
  const current = (entry = load(props.url));
  try {
    const result = await current.promise;
    if (entry === current) {
      src.value = result;
      // Keep decoded thumbnails until the paginated row unmounts.
      observer.disconnect();
    }
  } catch (e) {
    if (entry === current) {
      error.value =
        e instanceof Error && e.message === "访问拒绝" ? e.message : "加载失败";
      release();
      emit("error", error.value);
    }
  }
}
onMounted(() => {
  observer = new IntersectionObserver(([e]) =>
    e.isIntersecting ? start() : release(),
  );
  observer.observe(box.value!);
});
onUnmounted(() => {
  observer.disconnect();
  release();
});
</script>
<template>
  <span ref="box" class="thumb"
    ><img v-if="src" :src :alt="title" /><span
      v-else-if="error"
      @click.stop="start"
      >重试</span
    ></span
  >
</template>
