# zhenxun-theme-miku

适用于 [zhenxun_bot](https://github.com/Copaan/zhenxun_bot) 的初音未来（Miku）色系主题

**版本: 0.2.0** · 适配资源版本 `>= 1.1.9`

## 特点

- **只覆盖、不复制**：主题不包含任何页面 HTML / 布局，所有模板都回退到 `default` 主题，上游更新页面结构不会把主题弄坏
- **全页面换色**：调色板 + 由脚本从 default 主题自动生成的配色覆盖，覆盖签到、菜单、帮助、自检、商店、个人信息、Bot 简介、关于、聊天排行、插件商店、统计、真寻银行等全部页面，日间 / 夜间模式均已适配
- **全套 Miku 立绘**：签到、菜单、帮助等处的随机角色图全部替换为 Q 版 Miku，夜间使用困困版
- **体积小**：约 2.3 MB

## 使用方法

1. 下载本仓库
2. 将 `miku` 文件夹放到 zhenxun_bot 的 `resources/themes/` 目录下
3. 对 Bot 发送 `ui theme miku` 启用主题

## 预览

| 签到 | 签到（夜间） | 自检 |
| --- | --- | --- |
| ![签到](./preview/sign.jpg) | ![签到夜间](./preview/sign_night.jpg) | ![自检](./preview/check.jpg) |

| 功能菜单 | 功能菜单（夜间） |
| --- | --- |
| ![菜单](./preview/plugin_menu.jpg) | ![菜单夜间](./preview/plugin_menu_night.jpg) |

| 单项帮助 | 统计 | 聊天排行（夜间） |
| --- | --- | --- |
| ![帮助](./preview/help.jpg) | ![统计](./preview/statistics.jpg) | ![排行](./preview/chat_rank_night.jpg) |

| 商店 | 插件商店 | Bot 简介（夜间） |
| --- | --- | --- |
| ![商店](./preview/shop.jpg) | ![插件商店](./preview/plugin_store.jpg) | ![简介](./preview/bot_profile_night.jpg) |

| 个人信息 |
| --- |
| ![个人信息](./preview/my_info.jpg) |

## 结构

```
miku/
├── palette.json              # 调色板（覆盖 default 的颜色 token）
├── theme.css.jinja           # default 的基础样式 + 下面两份覆盖
├── assets/css/_recolor.css   # 自动生成：把 default 页面里写死的粉色换成 Miku 配色
├── assets/css/miku.css       # 手写微调（自动生成无法安全覆盖的部分）
├── assets/ui/mahiro/         # 角色立绘（文件名需与 default 一致，被代码引用）
├── assets/ui/background/     # 柱状图背景
└── pages/**/assets/img/      # 各页面替换的图片
```

## 上游资源更新后

default 主题样式变化时，重新生成配色覆盖即可：

```bash
python tools/gen_overrides.py <zhenxun_bot>/resources/themes/default
# 查看无法自动处理的冲突，按需写进 miku/assets/css/miku.css
python tools/gen_overrides.py <zhenxun_bot>/resources/themes/default --report
```

## 版权提醒

仓库中的初音未来图片资源均来自 [みらつ/밋다다 @miratsu169](https://x.com/miratsu169)，未经其本人允许，不可用于商业用途
