俄羅斯方塊
===
[Package](requirements.txt)
---
| Package  | Version |
| :-- | :-- |
| pygame | 2.6.1 |
| python-socketio | 5.15.1 |
| aiohttp | 3.13.2 |
| requests | 2.31.0 |
| websocket-client | 1.6.0 |
| pyinstaller | 6.17.0 |

架構
---
```
Tetris
├── tetris_online.py           # 遊戲主程式
│   └── net_client.py          # 連線模組
└── server.py                  # 伺服器程式碼
```
安裝
---
1. 安裝 Python 3.7 以上版本
2. 建立虛擬環境
```
python -m venv Tetris
```
3. 啟動虛擬環境
```# Windows
Tetris\Scripts\activate
# macOS / Linux
source Tetris/bin/activate
```
4. 安裝所需套件
```
pip install -r requirements.txt
```
執行
--- 
1. 啟動伺服器
```
python server.py
```
2. 設定連線網址
---
請根據您的執行環境，修改 net_client.py 檔案中的 url 設定：
* 情境 A：本機開發測試 預設連線至本機伺服器 http://localhost:5000。
```python
# net_client.py
def __init__(self, url='http://localhost:5000'):
```

* 情境 B：連線至遠端伺服器 (如 Zeabur) 如果您已將 server.py 部署至 Zeabur，請將 url 修改為 Zeabur 提供的公網網址：
```python
# net_client.py
# 將網址替換為您的 Zeabur 部署網址
def __init__(self, url='https://tetris-server.zeabur.app'):
```
[!TIP] 連線小撇步：
* Zeabur 部署： 部署時請確保 PORT 設定與程式碼中的連線埠一致。
* 防火牆： 若連線失敗，請檢查您的防火牆是否允許 Python 程式透過 5000 埠進行通訊。

3. 啟動遊戲
```
python tetris_online.py
```