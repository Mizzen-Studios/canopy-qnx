# Retained SDK launcher guard — host-only

Eight callable retained launchers now require production guard ancestry before running any original code. Each refused an unguarded Python invocation. Removing the inserted preamble recovers the original bytes; no original file was deleted. Full path/hash mapping remains private.

| Route | Before SHA-256 | After SHA-256 |
|---|---|---|
| 1 | `ac1d3c0d70ab30e920de706d608c6b22fcb0a66a4712b215c05f289c81be909e` | `2a9edf1a3b4f345307f39e76734ade400b9bb35e1170d9be1d6f25cdcc4c4796` |
| 2 | `0d3bb1dc98671f74ae6a9e5c90b0ff7a5d56d02a01a849d3c3c469bc7682b086` | `6ea5e597c8234690ccdeb36ef6551cebac610e411a316ed689638f0d6b283593` |
| 3 | `d4436f2b4625d9d58cff91f0b9d703c74b422ace7210ecd8fd3329c39f06ee78` | `8189951fa7b5af4ba57ee71b39548a20e4d99dd807d434956ccaf6e72804299a` |
| 4 | `e1931c421b3fa3a64687a9b4ed1c7847c5c1678c5314caede92e47556daa323a` | `8fe921932f49bd987bea5861f0e3b803223f46b0bbc2ac52c5889167acc567ca` |
| 5 | `d4e989b88d4ed9a5f179e72e27212413a890782cd1b88c9b24dc6e106337a5b7` | `5b7793a235edb13a7d15f2631d529ece046f112fc4f035c4c1b5adf4cdbb3f47` |
| 6 | `afd6d905eadd004c717494882781687c188b1d021b059b04b62c8f420fe02a61` | `af350b9ea92147df5a6b2358a835f0c519c09fad3deb85f7a86339f4c9635bc0` |
| 7 | `6951011c1d6b1d3bee3d482df03fb7f83ed51227326d4824008286cbaf2b48d9` | `e4b1a61e4936008655245f512a200ddd94359182117cca20c4499198a8eacb82` |
| 8 | `3f344b66c3e84c915b8c6e6177ecf66ac86ccbbdafc4f1561171a08939b62a9b` | `28c8c4dd1bc85f7ca35a15cd7eb9678679621926cb558cfac503fa479bb880ff` |

The follow-up census still found two retained EDU owner-lab controller copies with direct SDK launch code and no guard check. Exclusivity is not established. No exception, inventory installation, preflight or boot.

## 10 December follow-up

The two private EDU owner-lab controller copies now also require the
production guard before original code runs. Both refused unguarded
Python invocation. Both shared the same before and after digests:

- Before: `67401b27e51cc1cbae974bde8b3190e89142c14ea3ff83cf738f86bbf4db39fd`
- After: `464212aa017e4c35cbe9486ea1433b4cfc8bb686f31e2da046a234c27ea04644`

The broader read-only census found eleven additional direct-launch code
candidates in retained shared snapshots. None were executed or changed.
The guard was idle, but exclusive coverage remains unproved. The live
queue check still refused 200 records. No install, preflight or boot.
