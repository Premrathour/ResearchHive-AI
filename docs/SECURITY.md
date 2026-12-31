# Local threat model and release review

ResearchHive is an unauthenticated single-user MVP. Use a trusted account
and device. Keep FastAPI, Next and Ollama on loopback. Never publish them
through a tunnel, public proxy, LAN binding or forwarded port.

| Surface | Controls reviewed | Remaining exposure |
| --- | --- | --- |
| Retrieved instructions | Fixed tools, typed responses, pre-retrieval search vocabulary, selected source IDs, budgeted loops and independent citation checks | Injection can still change an answer. Inspect evidence and never execute retrieved instructions |
| Network and SSRF | Fixed provider destinations, validated loopback Ollama without redirects or proxy inheritance, no backend fetching of returned links | User-clicked URLs can be hostile. DDGS relies on third-party behavior. Internet queries disclose terms |
| Files and path traversal | Extension, MIME, signature, length and hash checks. SQLite blobs avoid user paths. Default 10 MiB, 200 pages, two million extracted characters and a 20 s worker deadline | PyMuPDF is native code. Worker isolation is limited. Linux memory cap does not apply on Windows. Avoid untrusted complex files |
| XSS and exports | Escaped report data, React text nodes, known citation labels and HTTP(S) link checks. Browser injection fixture stayed inert | Other Markdown readers may handle links or markup differently |
| Credentials and logs | Server-only configuration, secret fields, allowlisted launcher output, request summaries and exception types. Setup logs progress only | Database, Qdrant, user exports, traces and failure logs may expose content. Protect local files, review before sharing |
| Browser and process boundary | Loopback CORS and foreign write rejection, single API worker, random stop flag plus PID identity checks and a Windows job | Local clients can bypass browser protections. No user authentication, disk encryption by the app or protection from local malware. Host networking shares local services |
| Installation | Locked package versions, opt-in weights, no global policy change, no name-based kills or automatic system installers | Package installation can run upstream scripts. Review source, lockfiles and downloaded archives. Use a normal user |

Offline mode blocks application research providers. It cannot police
system updaters, browser extensions, package managers or another running
daemon. Disable Ollama cloud features locally. Never enable hosted tracing.
Back up before changes and keep results private.

## Dependency checks

The release audit found no npm advisories in the lock. OSV query access
failed, including a retry. Version-specific PyPI metadata flagged
[torch](https://github.com/advisories/GHSA-rrmf-rvhw-rf47) and
[setuptools](https://github.com/advisories/GHSA-xmj3-9gf7-h52w).
The optional CPU lock now selects torch 2.13.0 and setuptools 84.2.1.
The repeated metadata check returned no active advisories for the 99 PyPI
entries or torch's upstream 2.13.0 record. This is a point-in-time metadata
check. It does not scan native binaries, independently verify the CPU wheel
or cover OS packages. Test the updated CPU stack on Windows before release.

Recheck `npm audit --prefix apps/web` and `uv audit --project apps/api --locked`
where registry access is permitted. Review changes manually. Avoid automatic
force upgrades and never put keys or private files into bug reports.
