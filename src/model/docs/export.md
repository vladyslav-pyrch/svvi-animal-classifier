---
type: interface
---
# Serving the selected flip model in C#

By **Vladyslav Pyrch**

**All 2,618 held-out photographs produced the same winning class in Keras and ONNX Runtime.** We compared all ten scores for each photo. The largest absolute difference was 0.000000954. The classifier still got 1,804 answers right (68.91%). Agreement measures how faithfully the application runs the trained network. The [four-network study](experiments.md) measures classification quality.

## Approved bundle

[The validation decision](experiments/selection.json) selected `flip` at epoch 11 with 1,811 correct validation decisions. The [exporter](../export.py) verifies the training record, class order, checkpoint and both saved files, reloads the network, checks an asymmetric input and traces `training=False`. Random horizontal reflection and dropout are inactive. No retraining, quantization or new selection took place.

| Identity | SHA-256 |
|---|---|
| Split manifest | `e9224d81211e4414fe6516d7b3be8e90ee65a4e968300eb67d0d612cdc833e01` |
| `flip.hdf5` | `ffabef1819883a706d89c0adb5c565491250ea9c7004b6518f2b3656fc687cf3` |
| [model.onnx](../bundles/flip-v1/model.onnx) | `ca40837063f85e906b28404568ba204a660c1b4a610c97ec718b9fdac3d7774a` |
| [manifest.json](../bundles/flip-v1/manifest.json) | `240e3c19bea443846d82ac5e55137499d472a387b4c5e2819bc628a83443f3b4` |

The two files in `bundles/flip-v1` are the complete runtime bundle. The [API project](../../backend/Svvi.AnimalClassifier.Api.csproj) copies them into `model/` at build and publish time. The [C# loader](../../backend/Features/ClassifyImage/AnimalClassifier.cs) pins the manifest digest independently, checks the graph bytes before opening a session and checks the actual input and output metadata. Missing files, an edited class name or an incompatible graph prevent startup. Both new exports on this machine produced identical hashes.

### Inference contract

- Fixed input `image`, float32 NHWC `[1,64,64,3]`. The [C# decoder](../../backend/Features/ClassifyImage/ImageInput.cs) reads JPEG or PNG in stored orientation, ignores EXIF rotation, retains RGB without compositing alpha, stretches the entire image to 64 × 64 with Pillow-compatible bilinear filtering and divides by 255 once. Preprocessing runs outside the graph.
- Each resize pass rounds to 8 bits. Matching Pillow 13 requires vertical filtering first when height exceeds 64 and twice the width is less than height plus 64. The first implementation always resized horizontally first. Sixteen tall test photos then differed by one intensity level, with a maximum score error of 0.01111. Correcting the order restored exact pixel agreement. The synthetic portrait guards this case.
- Fixed output `probabilities`, float32 `[1,10]`. Softmax is already in the graph. Use the first maximum, including for ties. The ordered `classes` array maps each index to the original Italian key and English label. For example, index 2 is `elefante` and its label is `elephant`. The [HTTP guide](../../../docs/architecture.md) describes the client response.

## Parity results

Keras 3.16.0 with TensorFlow 2.22.1 and Python 3.13.5 produced float32 references on the Windows x64 CPU. Conversion used tf2onnx 1.18.0, ONNX 1.24.0 and opset 17. Verification used .NET 11.0.1, Microsoft.ML.OnnxRuntime 1.32.0 CPU and SkiaSharp 4.159.0. The API was also published for Linux x64 and tested in a local ASP.NET 11.0.1 container.

Before conversion we fixed an absolute tolerance of `1e-5` to match the reload check, plus a relative tolerance of `1e-4` for float32 accumulation differences across CPU kernels. Each element must satisfy `abs(actual - expected) <= 1e-5 + 1e-4 * abs(expected)`. Every score must be finite and in [0,1], with sum error at most `1e-5`. Require exact agreement on index, key and label, even near ties. Allow `1e-7` normalized pixel error, far below one 8-bit intensity step.

| Input set | Images | Max pixel error | Max tensor score error | Max HTTP score error | Changed winners |
|---|---:|---:|---:|---:|---:|
| Synthetic patterns | 15 | 0 | 3.8743e-7 | 3.8743e-7 | 0 |
| Animals-10 test split | 2,618 | 0 | 9.5367e-7 | 9.5367e-7 | 0 |

Both HTTP runs, in-process on Windows and over loopback to Linux, reached the same maxima. Largest absolute sum error was 1.8675e-7 or less. All 26,180 real-image scores passed per path. These results cover this checkpoint and tested CPU paths. Repeat after changing the converter, model, decoder, runtime or target platform.

## Repeat the checks

**On a clean checkout**, use the repository root and .NET 11. No local training data or Python runtime is needed for C# tests.

```powershell
dotnet test Svvi.AnimalClassifier.slnx -c Release --logger "console;verbosity=detailed" -- RunConfiguration.TreatNoTestsAsError=true
```

[ParityTests](../../../tests/Inference.Tests/ParityTests.cs) verifies hashes, feeds little-endian float32 tensors directly to ONNX Runtime and then posts the original bytes through the ASP.NET endpoint. The [portable references](../../../tests/fixtures/flip-v1/cases.json) include ten seeded pixel patterns optimized for one distinct output each with network weights frozen. Other cases include a mirrored input, an EXIF-tagged JPEG, transparent PNG, grayscale upscale and portrait reduction. These are diagnostic inputs with no animal photos or accuracy claims.

**To rebuild locally**, use the model project root and its activated Python 3.13 environment. The original `runs/flip/` files are required. The reviewed selection pins that exact training record. Use fresh destinations. Existing evidence is protected against replacement.

```powershell
python -m pip install -r requirements-export.txt
python export.py --output runs/flip/export-check
python parity.py --bundle runs/flip/export-check --output runs/flip/synthetic-check
```

Compare both printed hashes against the table. [parity.py](../parity.py) writes reference scores from the restored Keras model. A full test reference set already exists locally in `runs/flip/parity/`. To generate it in another workspace with the original split and run, execute `python parity.py --test-data data/prepared`. It verifies source hashes and checks reloaded predictions against the original evaluation. Keep this directory private and outside version control.

**For the complete sweep**, return to the repository root and use PowerShell.

```powershell
$env:SVVI_PARITY_DATA = (Resolve-Path src/model/runs/flip/parity).Path
dotnet test Svvi.AnimalClassifier.slnx -c Release --filter "FullyQualifiedName~ParityTests" --logger "console;verbosity=detailed" -- RunConfiguration.TreatNoTestsAsError=true
Remove-Item Env:SVVI_PARITY_DATA
```

Set `SVVI_PARITY_PORT` to the published loopback port to exercise a running local API. Unset it afterwards. Only the HTTP part uses this setting. [Packaging notes](../../../docs/deployment.md) describe the separate image check.

For a new approved model, create a new bundle version, review the class map and preprocessing, update the build input and manifest pin together, and regenerate both evidence sets. Investigate tensor errors at conversion first. When tensors agree but uploads differ, compare input pixels before changing any score tolerance. Recheck [affected consumers](../../../_shared/impact.md) before release.
