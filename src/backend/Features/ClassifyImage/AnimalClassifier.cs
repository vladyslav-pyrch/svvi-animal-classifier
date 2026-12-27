using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.ML.OnnxRuntime;

namespace Svvi.AnimalClassifier.Api.Features.ClassifyImage;

internal sealed record Animal(int Index, string Key, string Label);

/// <summary>One prediction. Scores are ordered as in the bundle and already include softmax.</summary>
internal sealed record Prediction(int Index, string Key, string Label, float Score, float[] Scores)
{
    internal static Prediction FromScores(float[] scores, Animal[] classes)
    {
        if (scores.Length != classes.Length || scores.Any(p => !float.IsFinite(p) || p < 0 || p > 1)
            || Math.Abs(scores.Sum(p => (double)p) - 1) > 1e-5)
        {
            throw new InvalidDataException("Expected a finite probability distribution.");
        }
        // Match numpy.argmax by retaining the first maximum in case of a tie.
        var index = Array.IndexOf(scores, scores.Max());
        var animal = classes[index];
        return new(index, animal.Key, animal.Label, scores[index], scores);
    }
}

/// <summary>One checked CPU session per host. The manifest pin is independent of the model files.</summary>
internal sealed class AnimalClassifier : IDisposable
{
    internal const string ManifestHash = "d6fdfcb2639967d2ee7c6c3e7d3afe2be4267da72edd520959b579d5e22fd45f";
    private readonly InferenceSession session;
    private readonly Animal[] classes;
    private static readonly long[] InputShape = [1, ImageInput.Size, ImageInput.Size, 3];
    private static readonly string[] InputNames = ["image"];
    private static readonly string[] OutputNames = ["probabilities"];

    internal AnimalClassifier(string directory)
    {
        var manifest = File.ReadAllBytes(Path.Combine(directory, "manifest.json"));
        if (Digest(manifest) != ManifestHash)
        {
            throw new InvalidDataException("Unapproved inference manifest.");
        }

        using var document = JsonDocument.Parse(manifest);
        var root = document.RootElement;
        classes = root.GetProperty("classes").Deserialize<Animal[]>(JsonSerializerOptions.Web)!;
        if (root.GetProperty("schema").GetInt32() != 1 || root.GetProperty("version").GetString() != "deep160-v1"
            || classes.Length != 10 || classes.Where((animal, i) => animal.Index != i).Any())
        {
            throw new InvalidDataException("Incompatible classifier contract.");
        }

        var bytes = File.ReadAllBytes(Path.Combine(directory, "model.onnx"));
        if (Digest(bytes) != root.GetProperty("modelSha256").GetString())
        {
            throw new InvalidDataException("ONNX digest mismatch.");
        }

        using var options = new Microsoft.ML.OnnxRuntime.SessionOptions { IntraOpNumThreads = 1, InterOpNumThreads = 1 };
        session = new InferenceSession(bytes, options);
        if (!Matches(session.InputMetadata, InputNames[0], [1, ImageInput.Size, ImageInput.Size, 3])
            || !Matches(session.OutputMetadata, OutputNames[0], [1, 10]))
        {
            session.Dispose();
            throw new InvalidDataException("Unexpected ONNX tensor signature.");
        }
    }

    private static string Digest(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

    private static bool Matches(IReadOnlyDictionary<string, NodeMetadata> ports, string name, int[] shape)
        => ports.Count == 1 && ports.TryGetValue(name, out var port) && port.IsTensor
            && port.ElementType == typeof(float) && port.Dimensions.SequenceEqual(shape);

    /// <summary>Classify one row-major RGB image, already resized and divided by 255.</summary>
    internal Prediction Predict(float[] pixels, CancellationToken cancellation = default)
    {
        cancellation.ThrowIfCancellationRequested();
        if (pixels.Length != ImageInput.Size * ImageInput.Size * 3 || pixels.Any(x => !float.IsFinite(x) || x < 0 || x > 1))
        {
            throw new ArgumentException($"Expected a {ImageInput.Size} by {ImageInput.Size} normalized RGB image.", nameof(pixels));
        }
        using var input = OrtValue.CreateTensorValueFromMemory(pixels, InputShape);
        using var options = new RunOptions();
        using var registration = cancellation.Register(() => options.Terminate = true);
        try
        {
            using var result = session.Run(options, InputNames, [input], OutputNames);
            cancellation.ThrowIfCancellationRequested();
            return Prediction.FromScores(result.Single().GetTensorDataAsSpan<float>().ToArray(), classes);
        }
        catch (OnnxRuntimeException) when (cancellation.IsCancellationRequested)
        {
            throw new OperationCanceledException(cancellation);
        }
    }

    public void Dispose() => session.Dispose();
}
