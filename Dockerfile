FROM python:3.6

USER root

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