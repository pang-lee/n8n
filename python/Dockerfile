# 使用 slim 版本，體積小且較穩定
FROM python:3.11-slim

# 設定工作目錄
WORKDIR /app

# 設定時區
ENV TZ=Asia/Taipei

# 1. 安裝系統層級的編譯工具 (解決 Segmentation fault 的關鍵)
# 很多 Python 套件底層是 C 寫的，需要 gcc 才能正確安裝
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libc-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# 設定時區 (續)
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone
RUN apt-get update && apt-get install -y \
    gcc \
    libc-dev \
    libffi-dev \
    git \
    && rm -rf /var/lib/apt/lists/*

# 2. 複製 requirements.txt
COPY app/requirements.txt .

# 3. 安裝 Python 套件 (移除 pip 降級指令，直接用預設的通常最穩)
RUN pip install --no-cache-dir -U pip
RUN pip install --no-cache-dir -r requirements.txt

# 4. 複製程式碼
COPY ./app .

# 啟動指令
CMD ["python", "-u", "index.py"]