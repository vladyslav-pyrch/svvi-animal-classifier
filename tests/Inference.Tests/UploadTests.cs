using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using SkiaSharp;
using Svvi.AnimalClassifier.Api.Features.ClassifyImage;
using Xunit;

namespace Inference.Tests;

public class UploadTests(WebApplicationFactory<Program> host) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Ready_ReportsCheckedManifestAndServingRevision()
    {
        using var client = host.CreateClient();
        using var response = await client.GetAsync("/api/ready");
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.True(response.Headers.CacheControl?.NoStore);
        var status = await response.Content.ReadFromJsonAsync<Dictionary<string, string>>();
        Assert.NotNull(status);
        Assert.Equal(Environment.GetEnvironmentVariable("CONTAINER_APP_REVISION") ?? "local", status["revision"]);
        Assert.Equal("240e3c19bea443846d82ac5e55137499d472a387b4c5e2819bc628a83443f3b4", status["manifestSha256"]);
    }

    [Fact]
    public async Task BrokenMultipartBody_ReturnsBadRequest()
    {
        using var client = host.CreateClient();
        using var content = new ByteArrayContent("--test\r\n"u8.ToArray());
        content.Headers.ContentType = System.Net.Http.Headers.MediaTypeHeaderValue.Parse("multipart/form-data; boundary=test");
        using var response = await client.PostAsync("/api/classify", content);
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Fact]
    public async Task MissingImage_ReturnsBadRequest()
    {
        using var client = host.CreateClient();
        using var form = new MultipartFormDataContent();
        form.Add(new StringContent("test"), "other");
        using var response = await client.PostAsync("/api/classify", form);
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }

    [Theory]
    [InlineData("empty", 400)]
    [InlineData("duplicate", 400)]
    [InlineData("wrong-field", 400)]
    [InlineData("wrong-format", 415)]
    [InlineData("too-many-bytes", 413)]
    [InlineData("too-wide", 413)]
    public async Task InvalidUpload_ReturnsProblemDetails(string input, int status)
    {
        using var client = host.CreateClient();
        using var form = new MultipartFormDataContent();
        byte[] bytes = input switch
        {
            "empty" => [],
            "too-many-bytes" => new byte[ImageInput.MaxBytes + 1],
            "too-wide" => WidePng(),
            "wrong-format" => "not a photo"u8.ToArray(),
            _ => File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "fixtures", "cane.png"))
        };
        form.Add(new ByteArrayContent(bytes), input == "wrong-field" ? "other" : "image", "private.png");
        if (input == "duplicate")
        {
            form.Add(new ByteArrayContent(bytes), "image", "other.png");
        }
        using var response = await client.PostAsync("/api/classify", form);
        Assert.Equal(status, (int)response.StatusCode);
        Assert.Equal("application/problem+json", response.Content.Headers.ContentType?.MediaType);
        Assert.DoesNotContain("private.png", await response.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData("/api", 404)]
    [InlineData("/api/nonexistent", 404)]
    [InlineData("/api/classify", 405)]
    public async Task UnknownApiRouteOrWrongMethod_NeverServesHtml(string path, int status)
    {
        using var client = host.CreateClient();
        using var response = await client.GetAsync(path);
        Assert.Equal(status, (int)response.StatusCode);
        Assert.NotEqual("text/html", response.Content.Headers.ContentType?.MediaType);
    }

    private static byte[] WidePng()
    {
        using var bitmap = new SKBitmap(8193, 1);
        using var encoded = bitmap.Encode(SKEncodedImageFormat.Png, 100);
        return encoded.ToArray();
    }
}
