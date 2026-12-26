<script setup lang="ts">
import { computed, ref, nextTick, onMounted, onUnmounted } from "vue";
import { catalog, labels, type Fish } from "./model";
import type { Admin } from "./admin";
import Thumb from "./Thumb.vue";
import Editor from "./Editor.vue";
const props = defineProps<{ admin?: Admin }>();
const environment = props.admin?.environment ?? "● 生产只读";
const data = ref<Fish[]>([]),
  error = ref(
    props.admin
      ? "读取资源中…"
      : "生产只读 · 等待 Java 契约及身份验证，暂未开放访问",
  ),
  q = ref(""),
  filter = ref("全部"),
  page = ref(1);
const view = computed(() =>
  catalog(data.value, q.value, filter.value, page.value),
);
const stats = computed(() => {
  const slots = view.value.all.flatMap((f) => f.slots);
  return {
    鱼种总数: view.value.all.length,
    资源槽位: view.value.total,
    缺少引用: slots.filter((x) => x.state === "缺图").length,
    待审核: slots.filter((x) => x.state === "待审核").length,
  };
});
const id = ref(""),
  index = ref(-1),
  dirty = ref(false),
  busy = ref(false);
const current = computed(() => view.value.all.find((f) => f.id === id.value));
let focus: HTMLElement | null = null,
  top = 0,
  left = 0;
const grid = ref<HTMLElement>();
function go(target = "", slot = -1, push = true) {
  if (busy.value || (dirty.value && !confirm("放弃本地候选？"))) {
    history.replaceState(null, "", path());
    return;
  }
  if (!id.value && target) {
    focus = document.activeElement as HTMLElement;
    top = grid.value?.scrollTop || 0;
    left = grid.value?.scrollLeft || 0;
  }
  dirty.value = false;
  id.value = target;
  index.value = slot;
  if (push) history.pushState(null, "", path());
  nextTick(() => {
    if (grid.value) {
      grid.value.scrollTop = top;
      grid.value.scrollLeft = left;
      document.getElementById(focus?.id || "")?.focus({ preventScroll: true });
    } else document.querySelector("h1")?.focus();
  });
}
function path() {
  return (
    "/fish-admin/" +
    (id.value ? id.value + (index.value >= 0 ? "/" + index.value : "") : "")
  );
}
function route() {
  const [, , target, s] = location.pathname.split("/");
  go(target, /^[0-5]$/.test(s) ? +s : -1, false);
}
function update(f: Fish) {
  data.value = data.value.map((x) => (x.id === f.id ? f : x));
}
const denial = ref("");
async function refresh() {
  try {
    if (!props.admin) return;
    denial.value = await props.admin.denial();
    data.value = await props.admin.list();
    error.value = "";
    route();
  } catch (e) {
    error.value = String(e);
  }
}
onMounted(() => {
  if (props.admin) refresh();
  window.onpopstate = route;
  window.onbeforeunload = (e) => {
    if (dirty.value || busy.value) {
      e.preventDefault();
      e.returnValue = true;
    }
  };
});
onUnmounted(() => {
  window.onpopstate = null;
  window.onbeforeunload = null;
});
</script>
<template>
  <aside>
    <strong>◉　渔见 AI</strong><small>鱼鉴资源管理中心</small
    ><button @click="go()">▦　资源总览</button
    ><small class="foot">资源管理　/　V1.2 R2</small>
  </aside>
  <main>
    <header>
      <span>鱼鉴资源　 /　{{ current?.name || "全部鱼种" }}</span
      ><b>{{ environment }}</b> <slot />
    </header>
    <section v-if="error || (id && !current)">
      <h1>{{ error || "未找到鱼种" }}</h1>
      <button v-if="admin" @click="error ? refresh() : go()">
        {{ error ? "重试" : "返回总览" }}
      </button>
    </section>
    <template v-else-if="!current">
      <h1 tabindex="-1">资源总览</h1>
      <div class="stats">
        <div v-for="(n, k) in stats" :key="k">
          {{ k }}<strong>{{ n }}</strong>
        </div>
      </div>
      <section>
        <div class="bar">
          <input
            v-model="q"
            type="search"
            placeholder="搜索鱼名或 ID"
            aria-label="搜索"
            @input="page = 1"
          />
          <select v-model="filter" aria-label="状态" @change="page = 1">
            <option
              v-for="s in [
                '全部',
                '缺图',
                '加载失败',
                '访问拒绝',
                '待审核',
                '体积超标',
                '冲突',
                '未发布',
              ]"
              :key="s"
            >
              {{ s }}
            </option>
          </select>
          <span>共 {{ view.size }} 种</span
          ><template v-if="view.size > 20"
            ><button :disabled="page === 1" @click="page--">上一页</button
            >{{ page
            }}<button :disabled="page * 20 >= view.size" @click="page++">
              下一页
            </button></template
          >
        </div>
        <div ref="grid" class="grid" tabindex="0" aria-label="资源矩阵">
          <table>
            <thead>
              <tr>
                <th>鱼种 / ID</th>
                <th v-for="(l, i) in labels" :key="l">0{{ i }} {{ l }}</th>
                <th>完整度</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="f in view.rows" :key="f.id">
                <td>
                  <button :id="'fish' + f.id" @click="go(f.id)">
                    {{ f.name }}</button><small>{{ f.id }}</small
                  ><small v-if="f.conflicts.length">⚠ 冲突</small>
                </td>
                <td v-for="({ a, state }, i) in f.slots" :key="i">
                  <button
                    class="cell"
                    :id="f.id + i"
                    :aria-label="f.name + labels[i]"
                    @click="go(f.id, i)"
                  >
                    <Thumb
                      v-if="a?.url"
                      :key="a.thumb || a.url"
                      :url="a.thumb || a.url"
                      :title="labels[i]"
                      @error="a.state = $event"
                    />
                    <small v-if="state !== '已发布'">◇ {{ state }}</small>
                  </button>
                </td>
                <td>
                  {{ f.count }} / 6<br /><button
                    :id="'open' + f.id"
                    @click="go(f.id)"
                  >
                    工作台 →
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
          <p v-if="!view.size">没有匹配鱼种</p>
        </div>
      </section>
      <p>
        缩略图按需加载，缺少缩略图时下载原图。完整度按有效引用计，鱼种与内容需人工核对。
      </p>
    </template>
    <template v-else>
      <div class="bar">
        <button @click="go()">← 返回总览</button
        ><select
          :key="id"
          :value="id"
          :disabled="busy"
          aria-label="鱼种"
          @change="
            go(($event.target as HTMLSelectElement).value);
            ($event.target as HTMLSelectElement).value = id;
          "
        >
          <option v-for="f in view.all" :key="f.id" :value="f.id">
            {{ f.name }}
          </option>
        </select>
      </div>
      <h1 tabindex="-1">
        {{ current.name }} <small>{{ id }}</small>
      </h1>
      <p v-for="a in current.conflicts" :key="a.sha">
        ⚠ 未知或重复角色 {{ a.role }} · {{ a.url }} · {{ a.sha }}
      </p>
      <template v-if="index < 0">
        <div class="desk">
          <button
            v-for="({ a, state }, i) in current.slots"
            :key="i"
            @click="go(id, i)"
          >
            0{{ i }}　{{ labels[i]
            }}<img v-if="a?.url" :src="a.url" :alt="labels[i]" /><small
              >◇ {{ state }}　{{ a?.size }} B</small
            >
          </button>
        </div>
        <section>
          <h3>鱼环与知识卡顺序 · 模拟效果</h3>
          <div class="strip">
            <span v-for="({ a }, i) in current.slots" :key="i"
              ><img v-if="a?.url" :src="a.url" :alt="labels[i]" />0{{ i }}</span
            >
          </div>
        </section>
      </template>
      <template v-else
        ><div class="bar">
          <button @click="go(id)">六槽工作台</button
          ><button
            v-for="(l, i) in labels"
            :key="l"
            :class="{ primary: index === i }"
            @click="go(id, i)"
          >
            0{{ i }} {{ l }}
          </button>
        </div>
        <p v-if="denial">{{ denial }}，仅可浏览工作台</p>
        <Editor
          v-else-if="admin"
          :admin="admin"
          :key="id + ':' + index"
          :fish="current"
          :index
          @dirty="dirty = $event"
          @busy="busy = $event"
          @updated="update"
      /></template>
    </template>
  </main>
</template>
