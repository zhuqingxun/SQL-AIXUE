---
title: "CodeMirror 编辑器缺少 basicSetup 功能"
type: issue
status: closed
priority: medium
created_at: 2026-04-06T00:00:00
updated_at: 2026-04-06T12:00:00
---

# CodeMirror 编辑器缺少 basicSetup 功能

## 问题现象

编辑器当前仅有基础文本输入 + SQL 语法高亮，缺少 `basicSetup` 提供的常用功能：
- 无行号
- 无括号自动匹配
- 无自动缩进
- 无搜索/替换（Ctrl+F）
- 无代码折叠
- 无高亮当前行

## 根本原因

`@codemirror/basic-setup@6.x` 在 esm.sh CDN 上返回 404，无法通过 CDN 加载。原始代码使用了 `@codemirror/basic-setup@0.20.0`（0.x alpha），与 `@codemirror/lang-sql@6.8.0` 的 `@codemirror/state` 版本不兼容（0.x vs 6.x），导致多实例冲突，整个应用无法使用。

修复多实例问题时临时移除了 `basicSetup`，改用手动组合最小扩展（`history` + `defaultKeymap`）以恢复应用可用性。

## 影响范围

- 所有用户的 SQL 编辑体验
- 编辑器辅助功能完全缺失，学生需要手动处理缩进、括号等

## 已知 Workaround

当前 editor.js 使用手动扩展组合，编辑器基本可用（输入、SQL 高亮、撤销/重做）。

## 已尝试的方案

1. `@codemirror/basic-setup@0.20.0` via esm.sh → 与 lang-sql@6.x 的 state 版本冲突
2. `@codemirror/basic-setup@6` via esm.sh → 404
3. `@codemirror/basic-setup@6.0.1` via esm.sh → 404
4. `codemirror@6`（meta 包）via esm.sh → 实际是 CodeMirror 5（6.65.7），非 CM6
5. importmap + `?external=` 参数 → 无法解决跨域模块的 state 实例共享
6. `NoCacheStaticFiles` 修复 HTTP 缓存 → 已解决，但不解决 basicSetup 问题

## 建议修复方案

改用 **npm + bundler（esbuild/rollup）** 在本地打包 CodeMirror 到 `frontend/vendor/`：

```bash
# 示例：用 esbuild 打包
cd backend
uv add --dev esbuild  # 或用系统 Node.js
npx esbuild --bundle --format=esm \
  --external:none \
  frontend/src/editor-bundle.js \
  --outfile=frontend/vendor/codemirror-bundle.js
```

`frontend/src/editor-bundle.js`：
```js
export {EditorView, EditorState, basicSetup} from "@codemirror/basic-setup"
export {sql, MySQL} from "@codemirror/lang-sql"
```

这样所有 @codemirror/* 包共享同一个 state 实例，完全消除多实例问题。

## 参考

- 本次 E2E 测试会话（2026-04-06）
- 修复后的 `frontend/js/editor.js`（当前使用手动扩展组合）
- esm.sh 可用包验证：`@codemirror/view@6`(200), `@codemirror/state@6`(200), `@codemirror/basic-setup@6`(404)
