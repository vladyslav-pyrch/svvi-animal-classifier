---
type: interface
---
# Serving deep160 in C#

By **Vladyslav Pyrch**

**Keras and ONNX Runtime agreed on the winning class for all 2,618 test photos.** Across 26,180 scores, the largest absolute difference was 0.000001371. Classification accuracy was 74.94% (1,962 correct). Parity measures agreement between implementations. The [resolution experiments](resolution.md) measure recognition quality.

## Approved bundle

The [validation decision](resolution/selection.json) chose `deep160` at epoch 12, with 1,982 correct validation predictions (75.71%). The [exporter](../export.py) verifies the four-block model's [training record](resolution/deep160-training.json), input settings, selection, class order, saved architecture and weights. It checks an asymmetric input and traces the network with `training=False`. Horizontal reflection and dropout are inactive. No retraining or quantization is involved.

| Identity | SHA-256 |
|---|---|
| Split manifest | `e9224d81211e4414fe6516d7b3be8e90ee65a4e968300eb67d0d612cdc833e01` |
| `deep160.hdf5` | `00489826ee64f61887a079b34fdc4576e1875a317073c8bc2f6421b1409273e7` |
| [model.onnx](../bundles/deep160-v1/model.onnx) | `b21ae1680fbcc7d3b5ace5e4fc435d302410c749d601836f6c58db4e135a9fa6` |
| [manifest.json](../bundles/deep160-v1/manifest.json) | `d6fdfcb2639967d2ee7c6c3e7d3afe2be4267da72edd520959b579d5e22fd45f` |

Two separate exports produced the same hashes. The [API project](../../backend/Svvi.AnimalClassifier.Api.csproj) copies this pair to `model/` at build and publish time. The [C# loader](../../backend/Features/ClassifyImage/AnimalClassifier.cs) pins the manifest hash, verifies the graph bytes before opening a session and checks tensor metadata. A missing file, edited class name or incompatible graph prevents startup. Only `deep160-v1` enters the [Docker build](../../../Dockerfile). The [Azure release record](../../../docs/deployment.md#verified-deep160-release) ties this bundle to the serving image and the 15 portable checks on both hosted URLs. The [flip-v1 manifest](../bundles/flip-v1/manifest.json) belongs to the previous revision.

### Inference contract

- Fixed input `image`, float32 NHWC `[1,160,160,3]`. The [C# decoder](../../backend/Features/ClassifyImage/ImageInput.cs) reads JPEG or PNG in stored orientation, ignores EXIF rotation, discards alpha without compositing, stretches the entire image to 160 × 160 with Pillow-compatible bilinear filtering and divides by 255 once. Each image contains 76,800 values. Preprocessing runs outside the graph.
- Each resize pass rounds to 8 bits. The decoder applies the vertical filter first when height exceeds 160 and twice the width is less than height plus 160. The [portrait case](../../../tests/fixtures/deep160-v1/portrait.png) exercises this branch. Other inputs use the horizontal filter first. This order matters because rounding between axes can change the final pixels.
- Fixed output `probabilities`, float32 `[1,10]`. Softmax is already in the graph. Use the first maximum, including for ties. The ordered `classes` array maps each index to an Italian key and English label. Index 2 is `elefante`, or `elephant`. The [HTTP guide](../../../docs/architecture.md) shows a real response.

## Parity results

Keras 3.16.0 with TensorFlow 2.22.1 and Python 3.13.5 produced float32 references on Windows x64 CPU. The [reference generator](../parity.py) rechecked the original GPU evaluation's winners and ten probabilities for every test image. Conversion used tf2onnx 1.18.0, ONNX 1.24.0 and opset 17. Verification used .NET 11, Microsoft.ML.OnnxRuntime 1.32.0 CPU and SkiaSharp 4.159.0. HTTP tests covered the Windows test host and the packaged Linux x64 ASP.NET 11.0.1 service.

We retained the original float32 tolerance of `abs(actual - expected) <= 1e-5 + 1e-4 * abs(expected)`. Every score must be finite and in [0,1], with sum error at most `1e-5`. Require exact agreement on index, key and label, even near ties. Allow `1e-7` normalized pixel error, far below one 8-bit intensity step.

| Input set | Images | Max pixel error | Max tensor score error | Max HTTP score error | Changed winners |
|---|---:|---:|---:|---:|---:|
| Synthetic patterns | 15 | 0 | 6.5565e-7 | 6.5565e-7 | 0 |
| Animals-10 test split | 2,618 | 0 | 1.3709e-6 | 1.3709e-6 | 0 |

Both HTTP paths reached the same maxima. Largest absolute sum error was 2.1069e-7 or less. All 26,180 real-image scores passed per path. The direct tensor and pixel checks ran in the Windows test process. Repeat after changing the converter, model, decoder, runtime or target platform.

## Repeat the checks

On a clean checkout use the repository root and .NET 11. No local training data or Python runtime is needed for C# tests.

```powershell
dotnet test Svvi.AnimalClassifier.slnx -c Release --logger "console;verbosity=detailed" -- RunConfiguration.TreatNoTestsAsError=true
```

[ParityTests](../../../tests/Inference.Tests/ParityTests.cs) verifies hashes, feeds little-endian float32 tensors directly to ONNX Runtime and then posts the original bytes through the ASP.NET endpoint. The [portable references](../../../tests/fixtures/deep160-v1/cases.json) include ten seeded pixel patterns optimized for one distinct output each with network weights frozen. Other cases include a mirrored input, an EXIF-tagged JPEG, transparent PNG, grayscale upscale and portrait reduction. These diagnostic inputs carry no animal ground truth.

To rebuild locally use the model project root and its activated Python 3.13 environment. The original `runs/resolution/deep160/` files are required. The reviewed selection pins that exact training record. Use fresh destinations for each rebuild.

```powershell
python -m pip install -r requirements-export.txt
python export.py --output runs/resolution/deep160/export-check
python parity.py --bundle runs/resolution/deep160/export-check --output runs/resolution/deep160/synthetic-check
```

Compare both printed hashes against the table. The full test reference set exists locally in `runs/resolution/deep160/parity/`. To generate it in another workspace with the original split and saved run, execute `python parity.py --test-data data/prepared`. It checks the source hashes and predictions. Keep the photos and float arrays outside version control.

For the complete sweep, return to the repository root and use PowerShell.

```powershell
$env:SVVI_PARITY_DATA = (Resolve-Path src/model/runs/resolution/deep160/parity).Path
dotnet test Svvi.AnimalClassifier.slnx -c Release --filter "FullyQualifiedName~ParityTests" --logger "console;verbosity=detailed" -- RunConfiguration.TreatNoTestsAsError=true
Remove-Item Env:SVVI_PARITY_DATA
```

Set `SVVI_PARITY_PORT` to the published loopback port to exercise a running local API. Unset it afterwards. Only the HTTP part uses this setting. [Packaging notes](../../../docs/deployment.md) describe the separate image check.

For a new approved model, create a new bundle version, review class order and preprocessing, update the build input and manifest pin together, and regenerate both evidence sets. Investigate tensor errors at conversion first. When tensors agree but uploads differ, compare input pixels before changing any score tolerance. Recheck [affected consumers](../../../_shared/impact.md) before release.
