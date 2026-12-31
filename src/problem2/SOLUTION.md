# Problem 2: Diagnose Me Doctor

**Scenario:** Ubuntu 24.04 VM, 64GB disk, only runs an NGINX load balancer, storage stays at 99%.

**Assumptions:** single root filesystem, I have SSH and sudo. The task mentions two production issues but describes one, so this covers the one described.

## 0. First: protect traffic

A full disk on a load balancer can break log writes, buffering of large requests or responses, certificate renewal and package updates.

- Check that traffic is healthy: 5xx rate, latency, `tail /var/log/nginx/error.log` for `No space left on device`.
- If users are affected, shift traffic to a standby LB.
- Take a disk snapshot before deleting anything, if the platform allows it.
- Do not reboot: it destroys evidence, and the service may not start on a full disk.

## 1. Troubleshoot

```bash
df -h                              # which filesystem is full
sudo du -xhd1 / | sort -h          # largest directories, then drill down
sudo lsof +L1                      # deleted files still held open
journalctl --disk-usage            # size of the systemd journal
```

Follow the biggest directory. If `df` shows much more than `du`, suspect a deleted file that is still open.

## 2. Likely causes

| Cause | Evidence | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **A. NGINX logs not rotated** (most likely) | Large files in `/var/log/nginx` | Failed log writes, then failed requests | Copy what must be kept, `truncate -s 0 <log>`, fix logrotate | Daily rotation with compression, ship logs off the host |
| **B. Deleted log still held open** | `lsof +L1` shows nginx holding a deleted file | Space is not freed | `nginx -s reopen` | Keep the reopen signal in logrotate; truncate instead of `rm` |
| **C. Proxy cache too large** | Large `/var/lib/nginx` or cache directory | Slow or failed responses | Clear the cache, reload | Set `max_size` on `proxy_cache_path` |
| **D. System files** | Large journal, apt cache or old kernels | Updates fail | `journalctl --vacuum-size=500M`, `apt clean`, `apt autoremove` | Limit the journal size, remove unused packages automatically |

If all usage is legitimate, the disk is simply too small: grow it.

## 3. Verify and prevent

- After the fix: `df -h`, `nginx -t`, send a test request, confirm new log lines are written.
- Watch for one day: if usage climbs again, the cause is still there.
- Alert at 70% and 85%.
