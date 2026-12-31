# Troubleshooting

| Symptom | Next check |
| --- | --- |
| Setup closes or a tool is missing | Extract the full archive, use a short writable path, review `.hive/setup.log` and the [prerequisites](INSTALLATION.md). Reopen after PATH changes. Respect managed execution policies |
| Locked install fails | Check disk space, Python 3.11 x64, Node 24, internet and access to npm, PyPI and the PyTorch CPU index. Keep both lockfiles intact |
| Setup sees an existing .env | Compare with `.env.example`. Check for overrides in the launching shell. Older files can select mock hashing or allow online queries |
| BGE cannot load | Verify the cache belongs to this user and contains safetensors and tokenizer files. Rerun Setup for the optional download. Check free space, model host access and Microsoft Visual C++ runtime if native imports fail |
| Ollama unavailable | Open the installed app once, check the local model list and Test option 2. Use the default loopback port. Avoid running two daemons. No tunnel or key is needed |
| Model is listed but runs fail | Try Test options 3 and 4 separately. Inspect the first failed stage. Use Quick and a shorter question. If GPU detection fails, set `OLLAMA_CPU_ONLY=true` and restart. CPU generation can exceed deadlines |
| Port busy or duplicate start | Run Stop once for this checkout. Close manually started servers from their own terminals. Check Windows Resource Monitor for other listeners on 3000 or 8000. Never kill every Python or Node process |
| Launcher fails or ownership check fails | Review `.hive/server-error.log` and `server.log` privately. A stale PID is cleared automatically. If the record is corrupt, reboot after saving work, verify both ports are free and move only `.hive/instance.json` aside. Rerun Setup if the build is missing |
| Database or Qdrant locked | Stop all services using those files. Use one API process. Back up before retrying. Keep the matching index and database together |
| Upload fails or no evidence appears | Use an unencrypted PDF with selectable text. Check page count, size and selected IDs. Image-only pages require OCR outside the app. Empty results can reflect a threshold or missing evidence |
| Search unavailable | Offline mode blocks external queries. In online mode check provider status, terms and throttling. Do not bypass blocks. PDF-only runs remain local |
| Evaluation shows Not Yet Evaluated | Check `ml/evaluation/results/local/summary.json` and the last test output. A missing or invalid file cannot establish a score |
| Docker cannot reach the host | Return to native Windows. Never bind Ollama to all interfaces |
