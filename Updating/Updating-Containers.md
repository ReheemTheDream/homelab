Updating-Containers
sudo systemctl start server1-backup.service   # fresh backup first
cd ~/<app-folder>                             # folder with the app's docker-compose.yml
docker compose images                         # check tags: latest/release follow new versions; a number is pinned
docker compose pull                           # download newer images
docker compose up -d                          # recreate only what changed
docker compose ps                             # every container Up / (healthy)
docker image prune                            # remove old images