<p align="center"><img src="app/static/logo.svg" width="88" alt="logo"></p>

<h1 align="center">剧探</h1>

<p align="center">抖音 AI 原创短剧导航，双击就能在电脑上翻剧</p>

<p align="center">
<a href="https://github.com/yuanshengbo8-sketch/dramascout-desktop/releases/latest"><img alt="version" src="https://img.shields.io/github/v/release/yuanshengbo8-sketch/dramascout-desktop?label=version&color=0071e3"></a>
<img alt="platform" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS-555">
</p>

<p align="center">
<a href="https://github.com/yuanshengbo8-sketch/dramascout-desktop/releases/latest"><img alt="下载 Windows 安装包" src="https://img.shields.io/badge/%E4%B8%8B%E8%BD%BD%20Windows%20%E5%AE%89%E8%A3%85%E5%8C%85-%E5%8F%8C%E5%87%BB%E5%AE%89%E8%A3%85%EF%BC%8C%E4%B8%8D%E7%94%A8%E8%A3%85%20Python-0071e3?style=for-the-badge&logo=windows&logoColor=white"></a>
<br>
<sub>Mac 或想用脚本安装：看下面的 <a href="#快速开始">快速开始</a></sub>
</p>

「[剧探](https://yuanshengbo8-sketch.github.io/dramascout/)」的电脑版：抖音上创作者自己做的 AI 原创短剧，按热度、题材挑，每部都有一句话点评，点一下就去抖音看。

- 装好就能看：程序里自带一份剧集资料，没网也能翻
- 不用管更新：开着程序时每 72 小时自动从剧探网站下载最新的剧，也可以随时点「现在更新」
- 追剧清单存在你自己的电脑上，不用注册，也不上传
- 免费，没有广告；程序只读剧探网站上公开的资料

![首页](docs/screenshots/home.png)

| 第一次打开 | 「电脑版」面板 |
|---|---|
| ![第一次打开](docs/screenshots/welcome.png) | ![电脑版面板](docs/screenshots/panel.png) |

## 快速开始

**先知道这三件事**

1. 要用电脑（Windows 或 Mac）。
2. 不用写代码。Windows 下载安装包双击就装好；Mac 跑一个安装脚本。
3. 不花钱，不用账号。

**安装**

- **Windows：** 到 [最新版本](https://github.com/yuanshengbo8-sketch/dramascout-desktop/releases/latest) 下载 `DramaScout-Setup-版本号.exe`，双击安装。桌面会出现「剧探」。不用装 Python。
  第一次运行时 Windows 可能提示「Windows 已保护你的电脑」，点「更多信息 → 仍要运行」。
- **Mac：** 先装 [Python 3.12](https://www.python.org/downloads/)，再下载本仓库（右上角 **Code → Download ZIP**）并解压，右键 `install_mac.command` → 打开。

**打开**

双击桌面上的「剧探」（Mac 双击 `start_mac.command`）。会先出现一个黑色窗口，**别关它**，关了程序就退出了。浏览器会自动打开。

## 常见问题

**升级会丢数据吗？**
不会。Windows 再装一次新版安装包就行；脚本版覆盖程序文件，保留 `data` 文件夹。程序里有新版本时会提示。

**剧怎么更新？**
程序开着时每 72 小时自动从剧探网站下载一次最新资料；左下角「电脑版」里可以马上更新，也可以关掉自动更新。连不上网时继续用手头的资料。

**想换一台电脑？**
追剧清单存在安装文件夹下的 `data\mine.json`，把它复制到新电脑同一个位置就行。

**遇到问题？**
左下角「电脑版 → 复制诊断信息」，发到 [Issues](https://github.com/yuanshengbo8-sketch/dramascout-desktop/issues)。里面只有版本、系统、剧的数量和报错，没有你的追剧记录。

**出问题了怎么办？**
「设置 → 遇到问题 → 复制诊断信息」，然后到 [Issues](https://github.com/yuanshengbo8-sketch/dramascout-desktop/issues/new/choose) 贴上来。里面没有密钥，也没有你写的内容。

**怎么彻底删除？**
- 安装包版：在 Windows「设置 → 应用」里卸载「剧探」，卸载时会问要不要一起删掉数据
- 脚本版：直接删除整个文件夹

## 隐私

- 服务只监听本机 `127.0.0.1`，不对局域网和外网开放
- 所有数据在 `data/` 文件夹里（安装包版在 `%LOCALAPPDATA%\Programs\DramaScout\data`）
- 启动时会向 GitHub 问一次最新版本号，用来提醒你升级，不上传任何内容；可以在「设置 → 版本与更新」关掉

## 自己打包安装包

装好 [Inno Setup 6](https://jrsoftware.org/isdl.php)，在仓库根目录运行

```
powershell -ExecutionPolicy Bypass -File installer\build_windows.ps1
```

更新记录见 [CHANGELOG.md](CHANGELOG.md)。
