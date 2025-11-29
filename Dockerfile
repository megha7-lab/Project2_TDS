FROM python:3.10-slim

Install necessary system packages for Google Chrome (Crucial for Selenium)

RUN apt-get update && apt-get install -y 

wget 

gnupg 

unzip 

&& rm -rf /var/lib/apt/lists/*

Install Google Chrome Stable

RUN wget -q -O - https://dl-ssl.google.com/linux/linux_signing_key.pub | apt-key add -
RUN sh -c 'echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google-chrome.list'
RUN apt-get update && apt-get install -y google-chrome-stable

Install Git (Needed if the build process needs it, though Heroku handled this)

RUN apt-get update && apt-get install -y git

Set working directory

WORKDIR /app

Copy requirement files and install Python dependencies

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

Copy the rest of the application files

COPY . .

Command to run the application using gunicorn

CMD gunicorn app:app --bind 0.0.0.0:$PORT