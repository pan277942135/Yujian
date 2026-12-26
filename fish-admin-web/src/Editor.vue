<script setup lang="ts">
import { computed, ref, onUnmounted } from "vue";
import { type Fish, labels, project } from "./model";
import type { Admin } from "./admin";
import { digest } from "./digest";
import { processFile } from "./images";
const props = defineProps<{
  fish: ReturnType<typeof project>;
  index: number;
  admin: Admin;
}>();
const emit = defineEmits<{
  dirty: [boolean];
  busy: [boolean];
  updated: [Fish];
}>();
const current = computed(() => props.fish.slots[props.index].a);
const busy = ref(false),
  visual = ref(false),
  content = ref(false),
  compress = ref(false),
  phase = ref("浏览"),
  blocked = ref(false);
const candidate = ref<{
    blob: Blob;
    w: number;
    h: number;
    url: string;
    sha: string;
    originalSha: string;
  }>(),
  source = ref<File>(),
  zoom = ref(-1);
let epoch = 0,
  work = Promise.resolve();
function clear() {
  epoch++;
  visual.value = content.value = false;
  source.value = undefined;
  if (candidate.value) URL.revokeObjectURL(candidate.value.url);
  candidate.value = undefined;
  emit("dirty", false);
  phase.value = "浏览";
}
onUnmounted(() => {
  epoch++;
  if (candidate.value) URL.revokeObjectURL(candidate.value.url);
});
function choose(file?: File) {
  if (!file || busy.value || blocked.value) return;
  clear();
  const token = epoch;
  source.value = file;
  phase.value = "校验中";
  emit("dirty", true);
  work = work.then(async () => {
    if (token !== epoch) return;
    try {
      const result = await processFile(file, !!props.index, compress.value);
      const sha = await digest(result.blob);
      const originalSha = result.blob === file ? sha : await digest(file);
      if (token !== epoch) return;
      candidate.value = {
        ...result,
        url: URL.createObjectURL(result.blob),
        sha,
        originalSha,
      };
      phase.value = "候选 · 等待人工确认";
    } catch (e) {
      if (token === epoch) {
        clear();
        phase.value = "校验失败 · " + (e instanceof Error ? e.message : "损坏");
      }
    }
  });
}
async function submit(restore = false) {
  const a = current.value,
    c = candidate.value,
    f = props.fish,
    i = props.index;
  if (
    !a ||
    busy.value ||
    blocked.value ||
    (restore && !!source.value) ||
    (!restore && (!c || !visual.value || !content.value))
  )
    return;
  if (
    !confirm(
      props.admin.environment +
        " · 仅改变 " +
        f.name +
        " " +
        f.id +
        " 0" +
        i +
        " " +
        labels[i] +
        "，" +
        (restore ? "恢复上一版本？" : "确认上传并发布？"),
    )
  )
    return;
  busy.value = true;
  emit("busy", true);
  try {
    const { updated, result } = await props.admin.commit(
      {
        fish: f,
        role: a.role,
        before: a,
        operationId: crypto.randomUUID(),
        action: restore
          ? { kind: "restore" }
          : {
              kind: "publish",
              blob: c!.blob,
              sha: c!.sha,
              originalSha: c!.originalSha,
              visual: true,
              content: true,
            },
      },
      (stage) => (phase.value = stage),
    );
    emit("updated", updated);
    clear();
    phase.value =
      "完成 · 回读一致 v" +
      result.v +
      (restore ? " · 已恢复" : " · 已生效") +
      " · SHA-256 " +
      result.sha;
  } catch (e) {
    blocked.value = true;
    phase.value = e instanceof Error ? e.message : "结果待确认，请刷新核查";
  } finally {
    busy.value = false;
    emit("busy", false);
  }
}
</script>
<template>
  <section>
    <h3>0{{ index }}　{{ labels[index] }} · 仅此槽位</h3>
    <div role="status" :class="{ danger: blocked || phase.includes('失败') }">
      {{ phase }}
    </div>
    <p v-if="!current || fish.conflicts.length">
      缺少绑定或存在冲突，请先核实角色。禁止写入。
    </p>
    <template v-else>
      <div class="pair">
        <div v-for="(item, k) in [current, candidate]" :key="k">
          <h4>{{ k ? "本地候选" : "当前版本 v" + current.v }}</h4>
          <button
            class="preview"
            :class="{ zoom: zoom === k }"
            @click="zoom = zoom === k ? -1 : k"
            :aria-label="k ? '放大候选' : '放大原图'"
          >
            <img v-if="item?.url" :src="item.url" :alt="labels[index]" /><span
              v-else
              >{{ k ? "等待选图" : "缺图" }}</span
            >
          </button>
          <p v-if="item">
            {{ "blob" in item ? item.blob.type : item.type }} · {{ item.w }} ×
            {{ item.h }} · {{ "blob" in item ? item.blob.size : item.size }} B
          </p>
          <small v-if="!k">{{ current.url }} · {{ current.time }}</small
          ><small v-else-if="source"
            >源文件 {{ source.name }} · {{ source.size }} B</small
          >
        </div>
      </div>
      <p>
        等比预览 ·
        点击放大后滚动查看，复点还原。源文件仅保留在本地，取消可撤销候选。
      </p>
      <p v-if="candidate">
        原件 SHA-256 {{ candidate.originalSha }}<br />候选 SHA-256
        {{ candidate.sha }}
      </p>
      <label
        class="drop"
        @dragover.prevent
        @drop.prevent="choose($event.dataTransfer?.files[0])"
        >拖放或选择 PNG / JPEG / WebP · ≤12 MB　
        <input
          type="file"
          :disabled="busy || blocked"
          accept="image/jpeg,image/png,image/webp"
          @change="
            choose(($event.target as HTMLInputElement).files?.[0]);
            ($event.target as HTMLInputElement).value = '';
          "
      /></label>
      <div class="bar">
        <label
          ><input
            type="checkbox"
            v-model="compress"
            :disabled="busy || blocked"
            @change="choose(source)"
          />
          本地优化（PNG 保持格式，其余转 WebP）</label
        ><button v-if="source && !blocked" :disabled="busy" @click="clear">
          取消候选
        </button>
      </div>
      <template v-if="candidate">
        <p
          v-if="candidate.blob.size > (index ? 400 : 200) * 1024"
          class="danger"
        >
          ⚠ 体积超标，优先核实文字与细节
        </p>
        <div class="bar">
          <label
            ><input type="checkbox" v-model="visual" />
            鱼种与清晰度已核对</label
          ><label
            ><input type="checkbox" v-model="content" /> 知识内容已核对</label
          >
          <button
            class="primary"
            :disabled="busy || blocked || !visual || !content"
            @click="submit()"
          >
            上传并发布
          </button>
        </div>
      </template>
      <button
        v-else-if="current.history && !source"
        class="danger"
        :disabled="busy || blocked"
        @click="submit(true)"
      >
        恢复上一版本
      </button>
    </template>
  </section>
</template>
