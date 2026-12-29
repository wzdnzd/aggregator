# build: docker buildx build --platform linux/amd64 -f Dockerfile -t wzdnzd/aggregator:tag --build-arg PIP_INDEX_URL="https://pypi.tuna.tsinghua.edu.cn/simple" .

FROM python:3.12.3-slim

LABEL maintainer="wzdnzd"

# github personal access token
ENV GIST_PAT=""

# github gist info, format: username/gist_id
ENV GIST_LINK=""

# customize airport listing url address
ENV CUSTOMIZE_LINK=""

# pip default index url
ARG PIP_INDEX_URL="https://pypi.org/simple"

# github download url prefix mirror (optional)
ARG GH_PROXY=""

WORKDIR /aggregator

# copy runtime files; binaries are downloaded on demand during build
COPY requirements.txt /aggregator
COPY subscribe /aggregator/subscribe
COPY clash/Country.mmdb /aggregator/clash/Country.mmdb
COPY subconverter/emoji.custom.toml /aggregator/subconverter/emoji.custom.toml

# install dependencies
RUN pip install -i ${PIP_INDEX_URL} --no-cache-dir -r requirements.txt \
    && python subscribe/binaries.py --gh-proxy "${GH_PROXY}"

# start and run
CMD ["python", "-u", "subscribe/collect.py", "--all", "--overwrite", "--skip"]
