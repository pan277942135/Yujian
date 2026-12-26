<script setup lang="ts">
import { ref, shallowRef, onMounted, onUnmounted } from "vue";
import App from "./App.vue";
import { returnPath } from "./java";
import { JavaAdmin, requireGrant, type JavaBindings } from "./java-admin";
const props = defineProps<{ bindings?: JavaBindings }>();
const message = ref("身份服务未配置 · 已禁止访问");
const admin = shallowRef<JavaAdmin>();
const pending = ref(false),
  subject = ref("");
let generation = 0,
  timer: number | undefined;
function clear(note: string) {
  generation++;
  window.clearTimeout(timer);
  admin.value = undefined;
  subject.value = "";
  message.value = note;
}
async function run(action: "load" | "login" | "logout") {
  const bindings = props.bindings;
  if (!bindings || pending.value) return;
  pending.value = true;
  if (action === "logout") clear("正在退出");
  const token = ++generation;
  try {
    const auth = bindings.identity;
    if (action === "logout") {
      await auth.logout();
      clear("已退出");
      return;
    }
    if (action === "login") await auth.login(returnPath(location.pathname));
    const p = await auth.session();
    if (token !== generation) return;
    requireGrant(p, ["read"]);
    if (subject.value && subject.value !== p.subject) {
      clear("账号已变更，请重新登录");
      return;
    }
    subject.value = p.subject;
    if (!admin.value) admin.value = new JavaAdmin(bindings, p.subject);
    window.clearTimeout(timer);
    timer = window.setTimeout(
      () => clear("会话已过期，请重新登录"),
      Math.min(2147483647, p.expiresAt - Date.now()),
    );
  } catch (e) {
    if (generation === token)
      clear(
        action === "logout"
          ? "服务端退出未确认，请重试"
          : e instanceof Error && e.message === "无操作权限"
            ? "无操作权限"
            : "请重新登录并核对会话",
      );
  } finally {
    pending.value = false;
  }
}
function resume() {
  if (admin.value && document.visibilityState === "visible") void run("load");
}
onMounted(() => {
  void run("load");
  document.addEventListener("visibilitychange", resume);
});
onUnmounted(() => {
  clear("");
  document.removeEventListener("visibilitychange", resume);
});
</script>
<template>
  <template v-if="admin"
    ><App :admin
      ><button :disabled="pending" @click="run('logout')">退出登录</button></App
    ></template
  >
  <template v-else
    ><aside>
      <strong>渔见 AI</strong><small>鱼鉴资源管理中心 · V1.2 R2</small>
    </aside>
    <main>
      <header>管理中心 · 身份验证</header>
      <section>
        <h1 role="status">{{ message }}</h1>
        <template v-if="bindings"
          ><button :disabled="pending" @click="run('login')">管理员登录</button>
          <button
            v-if="message.includes('退出未确认') || message === '无操作权限'"
            :disabled="pending"
            @click="run('logout')"
          >
            退出登录
          </button></template
        >
      </section>
    </main></template
  >
</template>
