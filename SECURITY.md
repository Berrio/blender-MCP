# Security policy

## Supported version

Security fixes currently target the latest `0.1.x` release.

## Design boundaries

- The Blender TCP bridge binds to loopback only.
- Arbitrary Python execution is intentionally not exposed.
- Filesystem paths are constrained by `BLENDER_MCP_WORKSPACE_ROOTS`.
- Mutating operations default to dry-run mode.
- A shared token is supported and recommended.

This does not isolate the server from other processes running as the same operating-system user. Do not process untrusted Blender files or add-ons on a privileged workstation.

## Reporting

Do not disclose a suspected vulnerability in a public issue. Use GitHub's private vulnerability reporting for this repository when available.
