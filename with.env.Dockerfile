# 使用 Ubuntu 20.04 作為基礎映像檔
FROM ubuntu:20.04

# 🆕 設定非互動式安裝，避免安裝過程中的提示
ENV DEBIAN_FRONTEND=noninteractive

# 🆕 更新套件列表，並安裝必要的依賴（原本只有 python3.8 和 python3-pip）
RUN apt-get update && \
    apt-get install -y \
    python3.8 \
    python3-pip \
    # 🆕 以下是新增的 Chrome 相關依賴
    wget \
    gnupg \
    unzip \
    curl \
    xvfb \
    fonts-liberation \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libdrm2 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libx11-xcb1 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    xdg-utils \
    && rm -rf /var/lib/apt/lists/*  # 🆕 清理快取

# 🆕 安裝 Google Chrome
RUN wget -q -O - https://dl-ssl.google.com/linux/linux_signing_key.pub | apt-key add - && \
    echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google.list && \
    apt-get update && \
    apt-get install -y google-chrome-stable && \
    rm -rf /var/lib/apt/lists/*

# 🆕 安裝 ChromeDriver
RUN CHROMEDRIVER_VERSION=$(curl -sS chromedriver.storage.googleapis.com/LATEST_RELEASE) && \
    wget -O /tmp/chromedriver.zip http://chromedriver.storage.googleapis.com/$CHROMEDRIVER_VERSION/chromedriver_linux64.zip && \
    unzip /tmp/chromedriver.zip -d /tmp && \
    mv /tmp/chromedriver /usr/local/bin/chromedriver && \
    chmod +x /usr/local/bin/chromedriver && \
    rm /tmp/chromedriver.zip

# 安裝特定版本的 pipenv（用於 Python 虛擬環境和依賴管理）
RUN pip install pipenv==2022.4.8

# 建立工作目錄 /actual_price_registration_data
RUN mkdir /actual_price_registration_data  

# 將當前目錄（與 Dockerfile 同層）所有內容複製到容器的 /actual_price_registration_data 資料夾
COPY ./src /actual_price_registration_data/src
COPY ./setup.py /actual_price_registration_data
COPY ./genenv.py /actual_price_registration_data
COPY ./Pipfile /actual_price_registration_data
COPY ./Pipfile.lock /actual_price_registration_data
COPY ./README.md /actual_price_registration_data
COPY ./local.ini /actual_price_registration_data

# 設定容器的工作目錄為 /actual_price_registration_data，後續的指令都在這個目錄下執行
WORKDIR /actual_price_registration_data/

# 根據 Pipfile.lock 安裝所有依賴（確保環境一致性）
RUN pipenv sync

# 設定語系環境變數，避免 Python 編碼問題
ENV LC_ALL=C.UTF-8
ENV LANG=C.UTF-8

# 🆕 設定 Chrome 相關環境變數
ENV DISPLAY=:99
ENV CHROME_BIN=/usr/bin/google-chrome-stable
ENV CHROMEDRIVER_PATH=/usr/local/bin/chromedriver

# 建立 .env
RUN ENV=DOCKER python3 genenv.py

# 🆕 創建一個非 root 用戶來運行 Chrome（安全性考量）
RUN useradd -m -s /bin/bash chromeuser && \
    chown -R chromeuser:chromeuser /actual_price_registration_data

# 🆕 切換到非 root 用戶
USER chromeuser

# 啟動容器後，預設執行 bash（開啟終端）
CMD ["/bin/bash"]