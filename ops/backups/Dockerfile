# Conteneur de sauvegarde : pg_dump + cron (busybox crond). Fonctionne pareil sous Windows, Mac et Linux.
FROM postgres:17-alpine
RUN apk add --no-cache tzdata curl
COPY sauvegarde.sh test_restauration.sh entrypoint.sh /usr/local/bin/
COPY crontab /etc/crontabs/root
RUN sed -i 's/\r$//' /usr/local/bin/*.sh /etc/crontabs/root && chmod 755 /usr/local/bin/*.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]