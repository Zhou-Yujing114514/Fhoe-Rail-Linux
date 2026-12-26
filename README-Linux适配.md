# Fhoe-Rail · Linux / 云游戏网页版适配

> 本仓库是 [linruowuyin/Fhoe-Rail](https://github.com/linruowuyin/Fhoe-Rail) 的
> **Linux / 云游戏网页版适配分支**，让锄大地脚本能运行在 Linux 服务器 + 云·星穹铁道网页版环境。
> 所有适配均为平台分流，**与原版 Windows 客户端完全兼容**。

## 背景

原版 Fhoe-Rail 面向 **Windows 本地客户端**，键鼠通过 `win32` API 注入。本分支让它在 **Linux 服务器** 上，
通过浏览器（Chrome DevTools Protocol + X11）驱动 **云·星穹铁道网页版** 跑图：

- `utils/drivers/win32shim.py`：在 `sys.platform != "win32"` 时把 `win32*` 接口替换成 X11 兼容层；Windows 下是 no-op。
- `utils/drivers/_x11.py`：X11 XTEST 键鼠注入（键盘走这条，鼠标不走——见下）。
- `utils/drivers/cdp_bridge.py`：CDP 输入桥接 + **浏览器鼠标锁**核心实现（见专章）。

---

## 浏览器鼠标锁（Pointer Lock）功能说明

这是 Linux / 云游戏适配里**最关键、也最容易踩坑**的一环，在此完整说明。

### 1. 为什么需要它

云·星穹铁道网页版的画面是一个 `<video>` 推流元素，输入层是覆盖其上的 `DIV.game-player__event-layer`：

- 它只正确响应 **CDP dispatched 事件**，以及网页内 `dispatchEvent` 的、带 `movementX/Y` 的 `mousemove`；
- X11 的 `xdotool` 鼠标点击 / 相对移动**传不进这个游戏层**（键盘可以，鼠标不行）。

因此鼠标必须走 CDP 桥接。而"转视角"依赖浏览器原生 **Pointer Lock**：锁上之后，游戏把鼠标的相对位移
（`movementX/Y`）当作镜头旋转；没锁上时，同样的点击会被当成"平 A / 移动光标"，即典型的
「鼠标动了却不转视角」故障。

### 2. 根因：Linux Chromium 不支持 `unadjustedMovement`

云游戏网页在异步流程里调用：

```js
element.requestPointerLock({ unadjustedMovement: true })
```

`unadjustedMovement` 用来禁用鼠标加速，但 **Linux Chromium 不支持**，会抛：

- `NotSupportedError`（不支持该选项）；
- 异步流程里已丢失 user gesture 时还会 `NotAllowedError`。

结果 `document.pointerLockElement` 恒为 `null`，游戏永远进不了锁定态。表现为三种状态：

| 状态 | `pointerLockElement` | 表现 |
| --- | --- | --- |
| **A 真实锁** | `.game-player__event-layer` | 正常：鼠标吞入、视角跟随、点击落在正确位置 |
| **B 伪造锁** | 由 `Symbol.for('March7thAssistant.relativeMouse')` 注入的桩 | 通过 JS 劫持 `requestPointerLock` / `pointerLockElement` 伪装锁定，可派发相对位移 |
| **C 无锁** | `null` | 故障：鼠标指针可见、动鼠标不转视角、点击变平 A |

本分支的目标是把游戏稳定带入 **状态 A（真实锁）**，并保留状态 B 作为回退。

### 3. 修复实现（`utils/drivers/cdp_bridge.py`）

三件套配合工作：

1. **`_PL_STRIP` 剥离补丁**：在页面里包裹 `Element.prototype.requestPointerLock`，把 `options.unadjustedMovement`
   删掉后再调用原生函数，让 Linux Chromium 能真正加锁。通过
   `Page.addScriptToEvaluateOnNewDocument` 注入，**刷新页面后依然生效**，并用 `window.__fhPlStrip` 防重复注入。

2. **`ensure_pointer_lock()` / `_PL_ENSURE` 主动申请锁**：若未处于真实锁，则对 `.game-player__event-layer`
   调用 `requestPointerLock()`（带 `userGesture:True`），成功后**同步游戏 Pinia `gameMouse` store** 的内部指针状态
   （`isCursorLocked` / `isCursorVisible` / `isCursorStatusSynced` 等），避免"浏览器已锁但游戏以为光标可见"的错乱。

3. **`_REL_MOUSE` 相对鼠标脚本**：真实锁生效时，直接给 `document.pointerLockElement` 派发带
   `movementX/Y` 的 `mousemove`（维持状态 A）；否则回退到状态 B 的伪造锁路径。绝对坐标 `move_to` 在锁期间
   改走网页内 `dispatchEvent(movementX/Y=0)`，不会误触发视角旋转。

### 4. 一个必须注意的坑：chromedriver 路径

`cdp_bridge.enable()` 要启动一个 selenium driver 连到 CDP 端口才能注入上述补丁。早期版本把 chromedriver
路径**写死**成 `/root/March7thAssistant/...`，当部署根目录不同（如 `/root/m7a/March7thAssistant-2026.12.25/`）
或驱动子目录不同，selenium 报 `Unable to obtain driver for chrome` → `enable()` 直接失败 →
**`_install_pl_strip()` 与 `ensure_pointer_lock()` 从未执行** → 补丁没进页面 → 回到状态 C。

现已改为 `_find_chromedriver()`：从当前文件位置向上逐级探测 `3rdparty/WebBrowser/chromedriver`，
并支持环境变量 `MARCH7TH_DRIVER_PATH` 与 PATH 兜底。CDP 端口也会自动探测 `9222 / 9223`，不写死。

### 5. 验证方法

实机闭环验证（CDP `Runtime.evaluate` 只读诊断）：

```python
from utils.drivers import cdp_bridge
cdp_bridge.enable(9222)
print(cdp_bridge.ensure_pointer_lock())  # 期望 'locked:game-player__event-layer'
print(cdp_bridge._pl_status())           # 期望 'locked:game-player__event-layer'
```

页面侧：`window.__fhPlStrip === true` 说明剥离补丁已注入；`Element.prototype.requestPointerLock.toString()`
应能看到剥离逻辑。锁上后发一次 `mouseMoved`，视角应明显转动、小地图箭头同步变化。

---

## 已做改动（相对上游）

| 文件 | 改动 |
| --- | --- |
| `utils/drivers/win32shim.py` | 新增：win32 API 桩实现，让原 Windows 驱动接口在 Linux 下可调用；CDP 端口自动探测 9222/9223 |
| `utils/drivers/cdp_bridge.py` | 新增：CDP 输入桥接 + **浏览器鼠标锁**（剥离补丁、主动锁、Pinia 同步、相对鼠标）+ 串流帧同步 + `_find_chromedriver()` |
| `utils/drivers/_x11.py` | 新增：X11 XTEST 键鼠注入 + 屏幕尺寸探测 |
| `utils/drivers/keyboard_event.py` | Linux 走 pynput / Windows 保留 keybd_event 平台分流；退出前释放按键防幽灵按键 |
| `utils/drivers/mouse_event.py` | DPI 返回异常（桩返回 0）时回退 `scale=1.0`，修复视角旋转 / 校准全部失效 |
| `utils/flows/combat.py` | 主界面 / 战斗状态识别限定搜索区域，避免把大世界画面误判为主界面导致跳过战斗 |
| `utils/flows/handle.py` | F 扫描超时适配串流延迟（5→12s）+ 解谜兜底 |
| `utils/core/thresholds.py` | 识别阈值适配串流压缩帧（含传送点按钮 0.93→0.84） |
| `utils/vision/assets.py` | 地图收缩按钮搜索区域调整 |
| `utils/ui/record.py` / `utils/drivers/screen.py` | 录制模式除零修复 / 屏幕尺寸兜底 |
| `fhoe.py` | 入口平台分流、real_width 兜底、SIGTERM/atexit 释放按键 |
| `requirements-linux.txt` | 新增：去掉 Windows-only 依赖，补 selenium |
| `picture/map_points/4/map_4-3_point_6.webp` | 按当前地图锚点重制模板 |
| `README-Linux适配.md` | 本说明文档 |

## 环境要求与运行

```bash
# 依赖：Chrome(CDP 9222/9223) + Xvfb/Xtigervnc(:1) + xfwm4
pip install -r requirements-linux.txt
DISPLAY=:1 XAUTHORITY=/root/.Xauthority python fhoe.py --map 4-3_6
```

其余用法与原项目一致，详见 [README.md](README.md)。

## 已知限制

1. **4-3_6 路线后半段需重录**：游戏地图改版后该路线混入「梦境迷钟」解谜点，旧路线的 `w/d/f` 数值失效；传送已跑通，走图后半段需按新地图重录。详见 README「问题 7 详析」。
2. **串流延迟固有**：云串流双向往返约 0.4s，帧同步已做补偿，不能消除；疾跑决策读旧帧（N1）的完整修复需改截图层延迟补偿。
3. **远程暂停入口**：无头服务器无物理键盘，F7–F10 热键不可用，建议 WebUI 软暂停 / 信号方案（N4/S2）。
4. **截图源**：识别侧 X11 根坐标 vs 输入侧 CDP 视口 CSS 像素存在系统性错位风险（B5），根治为截图源换 CDP + 阈值回调（B7）。

## 声明

- 原项目版权归原作者所有；本分支仅供学习、研究使用。
- 请遵守游戏用户协议与相关法律法规，勿用于违规用途。
