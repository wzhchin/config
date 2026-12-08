/**
 * auto-remember-model — 切换模型后自动保存为默认模型
 *
 * Pi 内置行为：在 `/model` 里切换模型只对当前会话生效，需要手动按 Ctrl+S
 * 才会写入 settings.json。本扩展监听 `model_select` 事件（`/model` 选择、
 * Ctrl+P 切换），把选中的 provider/model 自动写入全局 settings.json 的
 * `defaultProvider` / `defaultModel`，等价于每次切换后自动按了 Ctrl+S，
 * 下次新会话会直接使用该模型。
 *
 * 说明：
 * - 会话恢复（resume 旧会话）不会触发 model_select，所以不会误改默认模型。
 * - 写入的是全局 agent 目录（PI_CODING_AGENT_DIR 或 ~/.pi/agent）下的
 *   settings.json，与内置 Ctrl+S 的行为一致；采用读-改-写，不会丢失其它配置。
 * - 若项目目录的 .pi/settings.json 也设置了 defaultProvider/defaultModel，
 *   项目级配置仍然优先生效。
 *
 * 放在 ~/.pi/agent/extensions/ 下会被自动发现；修改后可用 /reload 热重载。
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { readFile, writeFile } from "node:fs/promises";
import { homedir } from "node:os";
import { join } from "node:path";

export default function autoRememberModel(pi: ExtensionAPI) {
  pi.on("model_select", async (event, ctx) => {
    const { model, source } = event;
    // 文档保证 restore 不触发此事件，这里只是防御性处理
    if (source === "restore") return;

    const agentDir = process.env.PI_CODING_AGENT_DIR || join(homedir(), ".pi", "agent");
    const settingsFile = join(agentDir, "settings.json");
    const ref = `${model.provider}/${model.id}`;

    try {
      const raw = await readFile(settingsFile, "utf8");
      const text = raw.replace(/^\uFEFF/, "").trim();
      const settings = text ? JSON.parse(text) : {};
      if (settings.defaultProvider === model.provider && settings.defaultModel === model.id) {
        return; // 已是该默认模型，无需写入
      }
      settings.defaultProvider = model.provider;
      settings.defaultModel = model.id;
      // 与 Pi 内置 SettingsManager 的写入格式保持一致（2 空格缩进）
      await writeFile(settingsFile, JSON.stringify(settings, null, 2), "utf8");
      ctx.ui.notify(`已设为默认模型：${ref}`, "info");
    } catch (err) {
      ctx.ui.notify(
        `自动保存默认模型失败：${err instanceof Error ? err.message : String(err)}`,
        "warning",
      );
    }
  });
}
