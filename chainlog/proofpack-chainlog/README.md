# proofpack-chainlog

`proofpack-chainlog` is a practical proof notarization CLI for files and folders. It creates signed JSON manifests that record relative paths, byte sizes, SHA-256 hashes, a deterministic Merkle-style root hash, creation time, signer id, and HMAC-SHA256 signature. Later, it can verify the files and manifest signature, inspect manifest metadata, or publish a public-safe proof summary to a Chainlog Server `/events` endpoint.

The tool does not upload file contents. The `publish` command sends only a summary: root hash, file count, total size, creation time, signer id, signature algorithm, and signature.

## Install

```powershell
cd "C:\Users\Bigbo\OneDrive\Documents\github revamp\proofpack-chainlog"
python -m pip install -e .
```

## Commands

Set an HMAC secret for signing and verifying:

```powershell
$env:PROOFPACK_HMAC_SECRET = "replace-with-a-long-random-secret"
```

Create a manifest for a folder:

```powershell
proofpack-chainlog create .\docs --base . --signer-id "alice@example" --output proofpack-manifest.json
```

Verify the files and manifest later:

```powershell
proofpack-chainlog verify proofpack-manifest.json --base .
```

Inspect manifest metadata without reading the original files:

```powershell
proofpack-chainlog inspect proofpack-manifest.json
```

Publish a public-safe summary to Chainlog Server:

```powershell
proofpack-chainlog publish proofpack-manifest.json --server-url http://localhost:8787
```

This posts JSON to `http://localhost:8787/events`.

## Security Notes

- Do not publish secrets, file contents, credentials, private keys, tokens, or sensitive filenames if the file names themselves are confidential.
- `publish` does not upload file bytes or per-file hashes, but the root hash, file count, total size, timestamp, signer id, and signature may still reveal metadata.
- Keep the HMAC secret private. Anyone with the same secret can create manifests that verify for that signer id.
- Prefer `PROOFPACK_HMAC_SECRET` or another environment variable over `--hmac-secret` for routine use, because command-line arguments may be visible in shell history or process listings.
- Verification proves the current files match the signed manifest. It does not prove who controlled the signer id unless your team manages signer ids and HMAC secrets carefully.

## Development

```powershell
python -m pytest
```
