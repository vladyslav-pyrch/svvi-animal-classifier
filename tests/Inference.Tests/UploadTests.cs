using System.Net;
using Microsoft.AspNetCore.Mvc.Testing;
using SkiaSharp;
using Svvi.AnimalClassifier.Api.Features.ClassifyImage;
using Xunit;

namespace Inference.Tests;

public class UploadTests(WebApplicationFactory<Program> host) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task NonMultipartUpload_ReturnsUnsupportedMediaType()
    {
        using var client = host.CreateClient();
        using var content = new StringContent("not a multipart body");
        using var response = await client.PostAsync("/api/classify", content);
        Assert.Equal(HttpStatusCode.UnsupportedMediaType, response.StatusCode);
        Assert.Equal("application/problem+json", response.Content.Headers.ContentType?.MediaType);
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

    private static byte[] WidePng()
    {
        using var bitmap = new SKBitmap(8193, 1);
        using var encoded = bitmap.Encode(SKEncodedImageFormat.Png, 100);
        return encoded.ToArray();
    }
}
