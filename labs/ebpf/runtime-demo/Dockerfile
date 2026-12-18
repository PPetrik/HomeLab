FROM python:3.12-slim
RUN test -x /usr/bin/sha256sum && mkdir -p /tmp/homelab-ebpf-policy-demo && \
    chmod 755 /tmp/homelab-ebpf-policy-demo && \
    install -m 755 /usr/bin/cat /tmp/homelab-ebpf-policy-demo/reader && \
    printf 'Synthetic protected data\n' > /tmp/homelab-ebpf-policy-demo/protected.txt && \
    printf 'Synthetic control data\n' > /tmp/homelab-ebpf-policy-demo/control.txt && \
    chmod 444 /tmp/homelab-ebpf-policy-demo/*.txt
WORKDIR /app
COPY app.py index.html traffic.py /app/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/app.py"]
