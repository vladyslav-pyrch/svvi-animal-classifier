using Microsoft.AspNetCore.Http.Features;
using Microsoft.ML.OnnxRuntime;

namespace Svvi.AnimalClassifier.Api.Features.ClassifyImage;

/// <summary>Single file multipart endpoint. Image content, not the client filename, selects the decoder.</summary>
internal static class ClassifyImage
{
    // Allow a bounded amount of multipart framing beyond the image itself.
    private const int MaxBodyBytes = ImageInput.MaxBytes + 64 * 1024;

    internal static async Task<IResult> HandleAsync(HttpRequest request, AnimalClassifier classifier,
        CancellationToken cancellation)
    {
        if (request.ContentLength > MaxBodyBytes)
        {
            return Results.Problem(statusCode: 413, title: "Request too large.");
        }
        var limit = request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>();
        if (limit is { IsReadOnly: false })
        {
            limit.MaxRequestBodySize = MaxBodyBytes;
        }
        if (!request.HasFormContentType || request.ContentType?.StartsWith("multipart/form-data",
                StringComparison.OrdinalIgnoreCase) != true)
        {
            return Results.Problem(statusCode: 415, title: "Expected multipart/form-data.");
        }

        IFormCollection form;
        try
        {
            form = await request.ReadFormAsync(cancellation);
        }
        catch (BadHttpRequestException error)
        {
            return Results.Problem(statusCode: error.StatusCode, title: "Invalid request body.");
        }
        catch (InvalidDataException)
        {
            return Results.Problem(statusCode: 400, title: "Invalid multipart data.");
        }

        if (form.Files.Count != 1 || form.Files[0].Name != "image" || form.Files[0].Length == 0)
        {
            return Results.Problem(statusCode: 400, title: "Supply one nonempty file named image.");
        }
        var file = form.Files[0];
        if (file.Length > ImageInput.MaxBytes)
        {
            return Results.Problem(statusCode: 413, title: "Image exceeds 8 MiB.");
        }
        var bytes = new byte[file.Length];
        await using var stream = file.OpenReadStream();
        await stream.ReadExactlyAsync(bytes, cancellation);
        try
        {
            var input = ImageInput.Read(bytes, cancellation);
            return Results.Ok(classifier.Predict(input, cancellation));
        }
        catch (ImageRejected error)
        {
            return Results.Problem(statusCode: error.Status, title: error.Message);
        }
        catch (Exception error) when (error is OnnxRuntimeException or InvalidDataException)
        {
            return Results.Problem(statusCode: 500, title: "Inference failed.");
        }
    }
}
