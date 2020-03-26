FROM python:3.7

USER root

# Install geckodriver and firefox for unit testing purposes
RUN apt-get update && apt-get install -yq firefox-esr

RUN wget https://github.com/mozilla/geckodriver/releases/download/v0.25.0/geckodriver-v0.25.0-linux64.tar.gz
RUN mkdir geckodriver
RUN tar -xzf geckodriver-v0.25.0-linux64.tar.gz -C geckodriver
ENV PATH="${PATH}:${PWD}/geckodriver"

WORKDIR /home/root/sharekiosk

# Copy the requirements.txt files in
COPY requirements/docker.txt docker.txt
COPY requirements/local.txt local.txt
COPY requirements/base.txt base.txt

RUN pip install -r docker.txt
RUN pip install ptvsd

COPY . .
COPY entrypoint.sh .

ENTRYPOINT sh entrypoint.sh
