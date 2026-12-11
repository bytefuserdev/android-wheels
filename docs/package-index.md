# Static package index

The CLI can produce PEP 503-style simple index pages from archive metadata. It does not deploy them to a server or configure a DNS name.

## Generate pages

From the repository root:

```sh
python -m android_wheels.cli generate-index
```

To emit links with a deployment base URL:

```sh
python -m android_wheels.cli generate-index \
  --base-url https://wheels.example.invalid
```

The generator writes `simple/index.html` and one `simple/<normalized-name>/index.html` for each package that has an indexable validated artifact. With the current empty archive, it produces the root page with no package links.

The URL passed as `--base-url` is prepended to repository-relative artifact paths. For external artifacts, the recorded HTTPS URI is used. The configuration field `config/storage.yaml:external_base_url` is not read by the index command; pass `--base-url` explicitly when needed.

## Candidate catalog versus available packages

The names in [`config/package-catalog.yaml`](../config/package-catalog.yaml) are discovery candidates, not installable releases. In this checkout, every candidate has an empty version list in `metadata/packages.json` and there are no archived wheels.

## Which files are listed

The generator reads `packages/*/*/build-metadata.json`, and includes attempts only when `status` is `validated`. It requires a safe wheel filename and either an existing in-repository wheel file or an external HTTPS URI. It does not infer packages from directory names alone.

Each link includes the recorded `#sha256=` fragment. The index generator uses metadata recorded by archive/validation paths; it does not revalidate the wheel during page generation.

## Serve the index

Deploy the contents of `simple/` to a static host that preserves paths. The expected simple endpoint is `<base>/simple/`. This project has no deployment workflow or hosting configuration. See [installation](installation.md) for a pip example that becomes usable only after a maintainer deploys the pages.
