<script setup lang="ts">
import { ref, onMounted } from "vue";
import {
  JavaReader,
  publicDetail,
  publicList,
  returnPath,
  type IdentityProvider,
} from "./java";
import { labels } from "./model";
// No provider is installed until the owner's verified Java/IdP contract exists.
const props = defineProps<{ provider?: IdentityProvider }>();
const message = ref("身份服务未配置 · 已禁止访问");
const rows = ref<ReturnType<typeof publicList>>([]);
const detail = ref<ReturnType<typeof publicDetail>>();
const signedIn = ref(false);
let generation = 0;
async function guard(action: "load" | "login" | "logout", id?: string) {
  const token = ++generation;
  const auth = props.provider;
  if (!auth) return;
  detail.value = undefined;
  if (action !== "load") {
    rows.value = [];
    signedIn.value = false;
  }
  try {
    if (action === "logout") {
      await auth.logout();
      message.value = "已退出";
      return;
    }
    if (action === "login") await auth.login(returnPath(location.pathname));
    const reader = new JavaReader(auth);
    const list = publicList(await reader.read());
    const selected = id ?? returnPath(location.pathname).split("/")[2];
    const row = list.find((x) => x.id === selected);
    const result = row
      ? publicDetail(row, await reader.read(row.id))
      : undefined;
    if (token !== generation) return;
    rows.value = list;
    detail.value = result;
    signedIn.value = true;
    message.value = "公开投影只读 · 管理契约待核实";
  } catch (e) {
    if (token !== generation) return;
    signedIn.value = false;
    rows.value = [];
    const reason = e instanceof Error ? e.message : "";
    message.value =
      /^(会话已过期|无读取权限|服务请求失败 \d{3}|连接中断或超时)$/.test(reason)
        ? reason
        : "登录或数据校验未通过";
  }
}
onMounted(() => {
  void guard("load");
  window.onpopstate = () => void guard("load");
});
</script>
<template>
  <aside><strong>渔见 AI</strong><small>鱼鉴资源管理中心 · V1.2</small></aside>
  <main>
    <header>管理中心 · 身份验证</header>
    <section>
      <h1 role="status">{{ message }}</h1>
      <button v-if="provider" @click="guard(signedIn ? 'logout' : 'login')">
        {{ signedIn ? "退出" : "管理员登录" }}
      </button>
      <div class="bar">
        <button
          v-for="row in rows"
          :key="row.id"
          @click="guard('load', row.id)"
        >
          {{ row.name }}
        </button>
      </div>
      <template v-if="detail"
        ><p v-if="!detail.coverMatches">列表和详情封面不一致</p>
        <p v-if="detail.unknown.length">
          未知角色 {{ detail.unknown.join("、") }}
        </p>
        <div class="desk">
          <section v-for="(slot, i) in detail.slots" :key="slot.role">
            0{{ i }} {{ labels[i] }} · {{ slot.state
            }}<img v-if="slot.url" :src="slot.url" :alt="labels[i]" />
          </section></div
      ></template>
    </section>
  </main>
</template>
