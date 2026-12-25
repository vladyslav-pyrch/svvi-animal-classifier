using Microsoft.AspNetCore.Http.Features;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.ML.OnnxRuntime;
using Svvi.AnimalClassifier.Api.Features.ClassifyImage;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddSingleton(_ => new AnimalClassifier(Path.Combine(AppContext.BaseDirectory, "model")));
builder.Services.AddRateLimiter(options =>
{
    options.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
    options.AddConcurrencyLimiter("inference", limiter =>
    {
        limiter.PermitLimit = 2;
        limiter.QueueLimit = 4;
    });
});

var app = builder.Build();
// Verify the bundle before accepting any requests.
_ = app.Services.GetRequiredService<AnimalClassifier>();

app.UseStaticFiles();
app.UseRateLimiter();

app.MapPost("/api/classify", async (HttpRequest request, AnimalClassifier classifier, CancellationToken cancellation) =>
{
    // Bound the entire request before reading the form, allowing room for multipart framing.
    const int MaxBodyBytes = ImageInput.MaxBytes + 64 * 1024;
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
}).RequireRateLimiting("inference");

app.MapFallbackToFile("index.html");
app.Run();
