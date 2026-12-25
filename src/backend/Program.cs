using Microsoft.AspNetCore.RateLimiting;
using Microsoft.Extensions.FileProviders;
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
app.UseRateLimiter();
// The classifier was loaded and verified before the host started listening.
app.MapGet("/api/ready", (HttpResponse response) =>
{
    response.Headers.CacheControl = "no-store";
    return Results.Ok(new
    {
        revision = Environment.GetEnvironmentVariable("CONTAINER_APP_REVISION") ?? "local",
        manifestSha256 = AnimalClassifier.ManifestHash
    });
});
app.MapPost("/api/classify", ClassifyImage.HandleAsync).RequireRateLimiting("inference");

// A local Vite build can be served directly. Publish includes the same files in wwwroot.
var webRoot = Path.Combine(AppContext.BaseDirectory, "wwwroot");
if (!Directory.Exists(webRoot) && app.Environment.IsDevelopment())
{
    webRoot = Path.GetFullPath("../frontend/dist", app.Environment.ContentRootPath);
}
var index = Path.Combine(webRoot, "index.html");
if (File.Exists(index))
{
    var files = new PhysicalFileProvider(webRoot);
    app.Lifetime.ApplicationStopped.Register(files.Dispose);
    // Keep API routing (including 404 and 405) independent of static files and client navigation.
    app.UseWhen(context => !context.Request.Path.StartsWithSegments("/api")
        && (HttpMethods.IsGet(context.Request.Method) || HttpMethods.IsHead(context.Request.Method)), ui =>
    {
        ui.UseStaticFiles(new StaticFileOptions { FileProvider = files });
        ui.Run(context => Path.HasExtension(context.Request.Path)
            ? Results.NotFound().ExecuteAsync(context)
            : Results.File(index, "text/html; charset=utf-8").ExecuteAsync(context));
    });
}

app.Run();
