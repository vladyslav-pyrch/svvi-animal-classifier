using Svvi.AnimalClassifier.Api.Features.ClassifyImage;
using Xunit;

namespace Inference.Tests;

public class ContractTests
{
    private static readonly string Bundle = Path.Combine(AppContext.BaseDirectory, "model");

    [Theory]
    [InlineData("manifest.json", "cane", "gatto")]
    [InlineData("manifest.json", "deep160-v1", "flip-v1")]
    [InlineData("manifest.json", "160,", "64,")]
    [InlineData("manifest.json", "RGB", "BGR")]
    [InlineData("model.onnx", "", "")]
    public void Loading_RejectsEditedBundleBeforeInference(string file, string before, string after)
    {
        var temp = Directory.CreateTempSubdirectory();
        try
        {
            foreach (string path in Directory.GetFiles(Bundle))
            {
                File.Copy(path, Path.Combine(temp.FullName, Path.GetFileName(path)));
            }
            string target = Path.Combine(temp.FullName, file);
            if (file.EndsWith(".json", StringComparison.Ordinal))
            {
                var text = File.ReadAllText(target);
                Assert.Contains(before, text);
                File.WriteAllText(target, text.Replace(before, after));
            }
            else
            {
                var bytes = File.ReadAllBytes(target);
                bytes[^1] ^= 1;
                File.WriteAllBytes(target, bytes);
            }
            Assert.Throws<InvalidDataException>(() => new AnimalClassifier(temp.FullName));
        }
        finally
        {
            temp.Delete(recursive: true);
        }
    }

    [Fact]
    public void Predict_RejectsWrongShapeNonfinitePixelsAndDoubleRange()
    {
        using var classifier = new AnimalClassifier(Bundle);
        Assert.Throws<ArgumentException>(() => classifier.Predict(new float[160 * 160]));
        Assert.Throws<ArgumentException>(() => classifier.Predict(new float[64 * 64 * 3]));
        var pixels = new float[160 * 160 * 3];
        foreach (float invalid in new[] { float.NaN, float.PositiveInfinity, -0.01f, 255f })
        {
            pixels[^1] = invalid;
            Assert.Throws<ArgumentException>(() => classifier.Predict(pixels));
        }
    }

    [Fact]
    public void Cancellation_PreventsDecodeAndInferenceWithoutPoisoningSession()
    {
        using var classifier = new AnimalClassifier(Bundle);
        var cancelled = new CancellationToken(canceled: true);
        Assert.Throws<OperationCanceledException>(() => ImageInput.Read([], cancelled));
        var input = new float[160 * 160 * 3];
        Assert.Throws<OperationCanceledException>(() => classifier.Predict(input, cancelled));
        Assert.Equal(10, classifier.Predict(input).Scores.Length);
    }

    [Fact]
    public void ProbabilityContract_RejectsInvalidDistributionsAndKeepsFirstMaximum()
    {
        Animal[] classes = [new(0, "cane", "dog"), new(1, "cavallo", "horse")];
        Assert.Equal("cane", Prediction.FromScores([0.5f, 0.5f], classes).Key);
        Assert.Throws<InvalidDataException>(() => Prediction.FromScores([1], classes));
        Assert.Throws<InvalidDataException>(() => Prediction.FromScores([float.NaN, 0], classes));
        Assert.Throws<InvalidDataException>(() => Prediction.FromScores([0.7f, 0.2f], classes));
        Assert.Throws<InvalidDataException>(() => Prediction.FromScores([-0.2f, 1.2f], classes));
    }
}
