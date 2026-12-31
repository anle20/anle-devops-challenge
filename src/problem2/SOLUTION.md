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
df -hT; df -i                                        # which filesystem; blocks or inodes
sudo du -xhd1 / | sort -h                            # largest directories, then drill down
sudo find / -xdev -type f -size +500M -exec ls -lh {} +
sudo lsof -nP +L1                                    # deleted files still held open
journalctl --disk-usage
nginx -T | grep -nE 'access_log|error_log|proxy_cache_path|proxy_temp_path|client_body_temp_path|proxy_max_temp_file_size'
```

How to read it:

- `df` much higher than the `du` total: deleted-but-open files (or data hidden under a mount point).
- `df -i` at 100%: too many small files, not large ones.
- Otherwise follow the biggest directory.

I also check the usage graph: a steady slope means logs or cache growth, a sudden step means a change, an incident or a dump.

## 2. Likely causes

| Cause | Evidence | Impact | Recovery | Prevention |
|---|---|---|---|---|
| **A. Access/error logs not rotated** (most likely) | Large files in `/var/log/nginx`; `systemctl status logrotate.timer` failed or `logrotate -d /etc/logrotate.d/nginx` shows errors | Lost logs, failed writes | Ship or copy what must be kept, `truncate -s 0 <log>`, then fix rotation | Daily rotation with `maxsize`, run the timer hourly, compress, ship logs off the host |
| **B. Log volume too high** | Rotation works but files are still huge; `error_log ... debug`; one client or path dominates; upstream errors repeating | Same as A, plus may hide an attack or a broken upstream | Lower the log level, fix the upstream, rate limit the source, `nginx -t && systemctl reload nginx` | Alert on log rate; skip logging health checks; buffer and sample access logs |
| **C. Deleted log still held open** | `lsof +L1` shows nginx holding a deleted file; `df` and `du` disagree | Space is not freed | `nginx -s reopen` (or reload) | Keep the `postrotate` reopen signal in logrotate; truncate instead of `rm` |
| **D. Proxy cache or temp files** | `/var/lib/nginx` or the cache path is large | Slow or failed responses for large objects, cache write errors | Delete cache contents, set limits, reload | `proxy_cache_path max_size= min_free= inactive=`; limit `proxy_max_temp_file_size` |
| **E. systemd journal** | `journalctl --disk-usage` is large | Less room for everything else | `journalctl --vacuum-size=500M` | `SystemMaxUse=` in `journald.conf` |
| **F. OS clutter** | Large `/var/cache/apt`, `/var/lib/snapd`, old kernels in `/boot` or `/usr/lib/modules` | Updates fail, including security patches | `apt clean`, `apt autoremove --purge` | Unattended-upgrades with removal of unused packages |
| **G. Dumps and leftovers** | Files in `/var/crash`, `/var/lib/systemd/coredump`, `/tmp`, `/root`, `/home`, an oversized swapfile, packet captures | Disk fills in steps; crashes may point to a second problem | Move off the host, then delete; investigate the crash | Cap core dumps; no manual artefacts on production hosts |
| **H. Inode exhaustion** | `df -i` at 100% | New files cannot be created even with free space | Find the directory with most files (`du --inodes -xd2 / \| sort -n`) and clean it | Alert on inodes as well as bytes |
| **I. Compromise** | Unknown processes, files or cron jobs; unexpected outbound traffic | Data exposure, service abuse | Isolate, keep the snapshot, rebuild from a clean image, rotate TLS keys | Restrict SSH, patch, file integrity monitoring |
| **J. Disk is simply too small** | All usage is legitimate and expected | Recurs after every cleanup | Grow the disk and filesystem | Capacity trend alerts |

## 3. Verify and prevent

- After the fix: `df -h`, `nginx -t`, test a request end to end, confirm new log lines are written.
- Watch usage for at least one rotation cycle: 99% coming back means the cause is still there.
- Alert at 70% (ticket) and 85% (page), and on predicted time to full.
- Put the fix in configuration management, so a rebuilt VM gets it.
- If usage is stable and high by design, the problem is capacity or retention, not cleanup.
