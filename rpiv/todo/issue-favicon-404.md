---
title: "favicon.ico 缺失导致 404"
type: issue
status: closed
priority: low
created_at: 2026-04-06T00:00:00
updated_at: 2026-04-06T12:00:00
---

# favicon.ico 缺失导致 404

## 问题现象

每次页面加载时，浏览器自动请求 `/favicon.ico`，服务器返回 404。控制台出现：

```
Failed to load resource: the server responded with a status of 404 (Not Found)
@ http://localhost:8000/favicon.ico
```

## 根本原因

`frontend/` 目录下未提供 `favicon.ico` 文件。

## 影响范围

- 浏览器标签页无图标（显示默认空白图标）
- 控制台噪音，干扰调试时的错误日志阅读

## 已知 Workaround

无（不影响功能）

## 已尝试的方案

无

## 建议修复方案

在 `frontend/` 目录下放置一个 `favicon.ico`（或 `favicon.png`），并在 `index.html` 中添加 link 标签：

```html
<link rel="icon" type="image/png" href="favicon.png">
```

可用 SQL 主题相关图标，或直接使用 16x16 纯色占位 ico。

## 参考

- 本次 E2E 测试会话（2026-04-06）
