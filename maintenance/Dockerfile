FROM postgres:16-alpine
RUN apk add --no-cache python3
WORKDIR /app
COPY server/app/job_state.py /app/job_state.py
COPY maintenance/backup.py /app/backup.py
ENTRYPOINT ["python3", "-u", "/app/backup.py"]
