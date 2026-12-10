# 剧探：给 Claude 的项目说明

抖音 AI 原创短剧导航，双击就能在电脑上翻剧。本机运行的小程序：Python 后端只监听 127.0.0.1，界面是浏览器里的网页，数据全部存在用户自己的电脑上。

## 结构

- `app/` 程序本身。`server.py` 接口和网页文件，`sync.py` 从剧探网站下载最新资料（每 72 小时），`store.py` 追剧清单存本机，`config.py` 路径和设置，`update.py` 新版本提醒，`diag.py` 日志和诊断信息
- `app/site/` 打包时自带的一份剧探网站（`python tools/fetch_site.py` 从线上下载）。**不要手改**，网站的改动在网站仓库 `yuanshengbo8-sketch/dramascout` 里做
- `app/static/desktop.js|css` 电脑版专用：左下角「电脑版」面板、第一次打开的说明、把 localStorage 镜像到 `data/mine.json`。它在网站 `app.js` 之前加载
- `data/` 用户数据，首次运行自动创建，已写进 `.gitignore`。**里面可能有密钥和个人内容，绝不提交、不上传、不截图**
- `installer/` Windows 安装包（内置 Python，用户不用自己装）。`.github/workflows/windows-installer.yml` 在发布 Release 时自动打包上传；`test.yml` 在每次推送和 PR 时在 Windows、Mac 上跑冒烟测试
- `tools/` 开发用：`fetch_site.py` 更新自带的网站和资料，`screenshots.py` 截图，`smoke_test.py` 冒烟测试（用本地假网站测更新，不联网），`release.py` 发版

## 运行和测试

- 运行：`python -m app`（默认端口 8796，被占用会自动往后找）
- **测试、截图、演示一律用临时数据**：设环境变量 `DRAMA_SCOUT_DATA=<临时文件夹>`，或直接用 `tools/` 里的脚本（它们自己会设）。不要对着用户真实的 `data/` 或已安装的那份程序做实验
- 发版前：`python tools/smoke_test.py`。加了功能就在里面加一两行检查
- 改了界面：`python tools/screenshots.py`，然后**打开图片看一眼**。布局问题通常只有放了十几条像样的数据才看得出来

## 写代码的习惯

- 后端只用 Python 标准库能做的就不加依赖。每加一个第三方组件，安装包就变大、安装失败的可能就变多；确实要加时写进 `requirements.txt`，并把它加进 `installer/build_windows.ps1` 里那句 `import` 检查
- 设置项先在 `config.DEFAULTS` 里登记（不登记的存不进去）；密钥类写进 `SECRET_FIELDS`，不会发给网页
- desktop.js 里的 MutationObserver 只在按钮丢了时才重新放；改按钮文字前先比较，否则会自己触发自己、卡死页面（v0.1.0 开发时踩过）
- 重要的事用 `diag.log(...)` 记一笔（任务开始、外部服务失败和原因）。不要记密钥和用户写的内容；用户点「复制诊断信息」发来的就是这些
- 耗时超过一两秒的事放后台线程，网页靠每 5 秒一次的 `/api/state` 看进度，不要让一个请求卡几十秒
- 接口出错返回 `{"error": "给用户看的一句话"}`，说清原因和下一步，不要把报错原文丢给用户

## 界面和文案

- 风格是「苹果·纯净浅色」：浅灰底、白卡片、无描边无阴影、蓝色胶囊按钮，自动跟随系统深色模式。颜色、圆角、字体都用 `style.css` 顶部的变量，不要写死颜色
- 小字也要达到 4.5:1 的对比度（辅助文字用 `--ink-3`，不用 `--ink-4`）；键盘操作要看得见焦点；一页只有一个蓝色主按钮
- 文案写给不懂技术的人：大白话，说「怎么办」而不只是「出错了」。界面中文为主
- 开关类设置一动就保存，不要让人再去找「保存」按钮
- 空状态要告诉人下一步做什么
- 第一次打开的说明在 `desktop.js` 的 `welcome()` 里，网站上的按钮名字变了要跟着改

## 发版

1. 改 `app/__init__.py` 的版本号；在 `CHANGELOG.md` 顶部写这一版（给用户看的话，不是提交记录）
2. 提交并推送，看自动测试在 Windows 和 Mac 上都过了（`gh run list --limit 3`），然后 `python tools/release.py check`（会跑冒烟测试，并列出还没处理的 issue 和 PR）
3. `python tools/release.py publish`：打 tag、推送、创建 Release。发布说明自动取 CHANGELOG 这一版的内容加上「怎么升级」，标题固定是「剧探 vX.Y.Z」
4. 等几分钟，`gh release view vX.Y.Z` 确认安装包挂上了
5. **用 Release 上的安装包在自己电脑上覆盖安装一次**，打开，核对数据条数和设置都还在。不要用本地打的包代替，要测的是用户真正会下载的那个文件
6. 更新 `docs/CHECKLIST.md`，标清哪些实测过、哪些还要人工在别的系统上试

## 这台电脑和这类项目踩过的坑

- 带中文的 `.ps1` 和 `.iss` 必须存成**带 BOM 的 UTF-8**，否则 Windows PowerShell 5.1 和 Inno Setup 会读成乱码
- 安装路径只用英文（`%LOCALAPPDATA%\Programs\DramaScout`）：不少组件在中文路径下出错
- 安装包里的 Python 是嵌入版，它的 `._pth` 把搜索路径写死了，会**无视当前文件夹**。用它跑别处的代码，实际加载的还是已安装的那份程序和真实数据。测试副本要用普通的 Python
- Windows 上工作目录路径太长时启动不了 Python：测试副本放在 `build/` 这类短路径里
- 用 sed 改含反斜杠的行会把反斜杠吃掉；用 heredoc 写含引号的内容会失败。这两种情况直接用编辑工具
- Inno Setup 编译器是 32 位的，压缩大文件要 `LZMAUseSeparateProcess=yes`，不要用 `ultra64`
- 推送 `.github/workflows/` 下的文件需要 `workflow` 权限：`gh auth refresh -s workflow`
- 安装包没有签名，第一次运行会弹「Windows 已保护你的电脑」。README 里要写「更多信息 → 仍要运行」
- GitHub 上的 PR 删不掉；发错了就改标题

## 协作习惯

- 小改动直接提交到 main；较大的功能开分支走 PR
- 提交信息和发布说明用中文，写用户能感受到的变化
- 每轮开发结束，给出一份可以逐项打勾的核对清单（见 `docs/CHECKLIST.md`）
