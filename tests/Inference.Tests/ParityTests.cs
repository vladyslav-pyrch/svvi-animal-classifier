using System.Net.Http.Json;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Svvi.AnimalClassifier.Api.Features.ClassifyImage;
using Xunit;
using Xunit.Abstractions;

namespace Inference.Tests;

/// <summary>Always exercise the portable cases. An optional local sweep uses the original test set.</summary>
public class ParityTests(WebApplicationFactory<Program> host, ITestOutputHelper output)
    : IClassFixture<WebApplicationFactory<Program>>
{
    private sealed record Reference(string Image, string ImageSha256, string TensorSha256,
        float[] Scores, int Index, string Key, string Label);

    private sealed record Evidence(string ManifestSha256, string Source, double AbsoluteTolerance,
        double RelativeTolerance, Reference[] Cases);

    [Fact]
    public async Task KerasReferences_AgreeWithOnnxTensorsAndMultipartImages()
    {
        // A loopback port optionally exercises a locally published host or container.
        // The tensor comparison still runs directly through the C# session.
        using var client = Environment.GetEnvironmentVariable("SVVI_PARITY_PORT") is { Length: > 0 } port
            ? new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false })
            { BaseAddress = new Uri($"http://127.0.0.1:{ushort.Parse(port)}") }
            : host.CreateClient();
        var classifier = host.Services.GetRequiredService<AnimalClassifier>();
        await CheckAsync(Path.Combine(AppContext.BaseDirectory, "fixtures"), "synthetic", client, classifier);
        if (Environment.GetEnvironmentVariable("SVVI_PARITY_DATA") is { Length: > 0 } directory)
        {
            await CheckAsync(directory, "test", client, classifier);
        }
    }

    private async Task CheckAsync(string directory, string source, HttpClient client, AnimalClassifier classifier)
    {
        var evidence = JsonSerializer.Deserialize<Evidence>(
            File.ReadAllBytes(Path.Combine(directory, "cases.json")), JsonSerializerOptions.Web)!;
        Assert.Equal(source, evidence.Source);
        Assert.Equal(AnimalClassifier.ManifestHash, evidence.ManifestSha256);
        Assert.Equal(1e-5, evidence.AbsoluteTolerance);
        Assert.Equal(1e-4, evidence.RelativeTolerance);
        Assert.Equal(source == "test" ? 2618 : 15, evidence.Cases.Length);
        Assert.Equal(Enumerable.Range(0, 10), evidence.Cases.Select(c => c.Index).Distinct().Order());
        Assert.Equal(evidence.Cases.Length, evidence.Cases.Select(c => c.Image).Distinct().Count());

        var tensorErrors = new Errors();
        var uploadErrors = new Errors();
        double maxInput = 0;
        int changedInputs = 0;
        string? firstChanged = null;
        foreach (var reference in evidence.Cases)
        {
            string path = Path.Combine(directory, reference.Image);
            byte[] raw = ReadChecked(path, reference.ImageSha256);
            byte[] saved = ReadChecked(Path.ChangeExtension(path, ".f32"), reference.TensorSha256);
            Assert.Equal(160 * 160 * 3 * sizeof(float), saved.Length);
            var expected = MemoryMarshal.Cast<byte, float>(saved).ToArray();
            tensorErrors.Compare(reference, classifier.Predict(expected));

            var decoded = ImageInput.Read(raw);
            Assert.Equal(expected.Length, decoded.Length);
            double difference = 0;
            for (int i = 0; i < expected.Length; i++)
            {
                difference = Math.Max(difference, Math.Abs(decoded[i] - expected[i]));
            }
            if (difference > 1e-7)
            {
                firstChanged ??= reference.Image;
                changedInputs++;
            }
            maxInput = Math.Max(maxInput, difference);

            using var form = new MultipartFormDataContent();
            form.Add(new ByteArrayContent(raw), "image", "fixture.bin");
            using var response = await client.PostAsync("/api/classify", form);
            Assert.True(response.IsSuccessStatusCode, $"{reference.Image}: HTTP {response.StatusCode}");
            Assert.Equal("application/json", response.Content.Headers.ContentType?.MediaType);
            var prediction = await response.Content.ReadFromJsonAsync<Prediction>();
            uploadErrors.Compare(reference, Assert.IsType<Prediction>(prediction));
        }
        output.WriteLine($"{source}: {evidence.Cases.Length} cases. Input max {maxInput:G9}, changed {changedInputs} {firstChanged}");
        output.WriteLine($"Tensor {tensorErrors}. Upload {uploadErrors}.");
        Assert.True(changedInputs == 0 && tensorErrors.Failures == 0 && uploadErrors.Failures == 0,
            $"Input drift {changedInputs} {firstChanged}. Tensor {tensorErrors}. Upload {uploadErrors}.");
    }

    private static byte[] ReadChecked(string path, string digest)
    {
        var bytes = File.ReadAllBytes(path);
        Assert.Equal(digest, Convert.ToHexStringLower(SHA256.HashData(bytes)));
        return bytes;
    }

    private sealed class Errors
    {
        private double maximum;
        private double sumError;
        private int changedWinners;
        private string? first;
        internal int Failures { get; private set; }

        internal void Compare(Reference expected, Prediction result)
        {
            Assert.Equal(10, expected.Scores.Length);
            Assert.Equal(10, result.Scores.Length);
            Assert.Equal(expected.Index, Array.IndexOf(expected.Scores, expected.Scores.Max()));
            Assert.Equal(result.Index, Array.IndexOf(result.Scores, result.Scores.Max()));
            Assert.Equal(result.Scores[result.Index], result.Score);
            var changed = expected.Index != result.Index || expected.Key != result.Key || expected.Label != result.Label;
            if (changed)
            {
                changedWinners++;
            }
            double sum = Math.Abs(result.Scores.Sum(v => (double)v) - 1);
            sumError = Math.Max(sumError, sum);
            Assert.InRange(Math.Abs(expected.Scores.Sum(v => (double)v) - 1), 0, 1e-5);
            bool failed = changed || sum > 1e-5;
            for (int i = 0; i < 10; i++)
            {
                double target = expected.Scores[i];
                double value = result.Scores[i];
                Assert.InRange(target, 0, 1);
                Assert.InRange(value, 0, 1);
                double error = Math.Abs(value - target);
                maximum = Math.Max(maximum, error);
                failed |= error > 1e-5 + 1e-4 * Math.Abs(target);
            }
            if (failed)
            {
                first ??= expected.Image;
                Failures++;
            }
        }

        public override string ToString()
            => $"max {maximum:G9}, sum error {sumError:G9}, changed winners {changedWinners}, failures {Failures} {first}";
    }
}
