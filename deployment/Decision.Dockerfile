# Reuse the installed Debian application base; no second Python/model environment.
FROM ghcr.io/open-webui/open-webui@sha256:a537bbe1e6b428820f52ed4a029d7fff97062e24d5cf32c365fba36fd0542def
COPY jev/ /opt/jev/
RUN chmod 755 /opt/jev/jev
ENV LD_LIBRARY_PATH=/opt/jev
WORKDIR /opt/jev
ENTRYPOINT ["/opt/jev/jev"]
