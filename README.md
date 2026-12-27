# RunPilot 跑酷助手

适用于 Windows 的非官方 Last War 跑酷助手。用 OpenCV 从游戏画面定位人物和道具，预估接下来约 1.5 秒的路线，按住鼠标左键左右拖动。支持综合高分、体力优先、加速优先三种策略。

**[下载 Windows x64 版](https://github.com/hpyounghi-design/RunPilot/releases/latest/download/RunPilot-Windows-x64.zip)** · [版本与校验值](https://github.com/hpyounghi-design/RunPilot/releases/latest) · [反馈问题](https://github.com/hpyounghi-design/RunPilot/issues)

## 第一次使用

1. 在 Releases 下载 `RunPilot-Windows-x64.zip`，解压后双击 `RunPilot.exe`。免安装，无需 Python。程序默认停止，右侧先显示示例图。
2. 将游戏切到前台，使用横向窗口，保持画面中央、顶部里程和右下角鞋子完整可见。游戏客户区高度至少 620 像素，建议 900 像素以上。请暂停其他控制鼠标的工具。
3. 按 **F7** 仅观察，手动开始比赛，看看青色框是否跟随人物。若要切换到自动，先按 **F10**，再按 **F9**，松开鼠标。也可以在手动开局前直接按 F9，程序最多等待 120 秒。
4. **F10 停止并释放左键**。Esc 或鼠标右键也能停止，游戏本身可能同时响应它们。每次接管一局，需要自己开局或重开。

| 按键 | 功能 |
| --- | --- |
| F7 | 预览识别与建议方向，保留手动操作 |
| F9 | 等待赛道和人物连续出现后接管鼠标 |
| F10 | 停止观察或自动操作 |

<p><img src="sample.jpg" width="330" alt="录屏识别示例，绿色标记道具，红色标记危险区，青色标记人物和建议移动方向"></p>

绿色表示道具，红色表示危险区域，青色表示人物与建议移动方向。体力读数是视觉估计值。横移过头可将增益从 1.00 调至 1.10，移动不够可试 0.90。请先停止再调整。

## 能力和限制

- 识别鞋子、体力罐、盾牌、磁铁与金色小人，根据当前体力、增益效果和碰撞风险规划路线。遇到僵尸群、尖刺柱、锯片、巨人、旋转栏杆时预留避让距离。
- 按繁体中文界面和示例中的节日外观调试。游戏窗口标题须为 `Last War-Survival Game`。不同语言、换装、遮挡、卡顿、缩放和版本变化都可能影响识别。未在真实比赛中验证得分，不保证避开全部伤害。
- 自动模式会占用前台鼠标。失焦、画面长时间不更新或结算时会尝试停止并释放按键。程序在本机处理画面，不需要账号密码，也不会自动购买体力或复活。
- 使用前请确认游戏规则允许自动操作。请勿在反馈中公开账号、聊天内容或未经遮挡的个人信息。

## 开发与测试

在 Windows x64 上使用 Python 3.12（含 Tk）和 PowerShell，从仓库根目录运行以下命令。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe app.py
```

单元测试使用合成画面和模拟鼠标，无需真实游戏或原始录屏。使用自己的横向游戏录像离线测试时，运行下列命令。回放只读取视频，输出汇总统计，不接管鼠标。

```powershell
.\.venv\Scripts\python.exe replay.py "D:\Videos\run.mp4"
```

构建发布包时安装打包依赖，运行脚本。生成的 EXE、ZIP、依赖声明和 SHA-256 校验文件在 `dist` 下。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build.ps1
```

| 文件 | 用途 |
| --- | --- |
| `app.py`、`session.py` | 界面、快捷键、运行状态与退出保护 |
| `desktop.py` | Windows 前台截图与鼠标拖动 |
| `projection.py`、`sight.py` | 透视校正、赛道识别、人物与物体定位 |
| `pilot.py` | 跨帧跟踪和路线规划 |
| `replay.py`、`test_pilot.py` | 离线回放与自动化测试 |

## 许可证

原创代码按 [MIT 许可证](LICENSE) 开源。游戏名称、商标、`assets` 中的识别样本和 `sample.jpg` 内的游戏画面归相应权利人所有，不随原创代码授予 MIT 许可。项目与游戏发行方无隶属关系。Windows 包内附第三方依赖许可声明。
