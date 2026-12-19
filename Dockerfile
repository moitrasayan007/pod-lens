FROM python:3.12-slim
COPY server.py /app/server.py
USER 65532:65532
ENTRYPOINT ["python","-I","-B","-u","/app/server.py"]
LABEL io.docker.server.metadata='{"name":"pod-lens","type":"server","title":"Pod Lens","description":"Interpret Kubernetes container status","image":"pod-lens-mcp:1","tools":[{"name":"triage_pod"}]}'
