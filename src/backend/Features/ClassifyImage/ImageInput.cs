using SkiaSharp;

namespace Svvi.AnimalClassifier.Api.Features.ClassifyImage;

internal sealed class ImageRejected(int status, string message) : Exception(message)
{
    internal int Status { get; } = status;
}

/// <summary>Decode stored pixels, then reproduce Keras load_img with Pillow RGB bilinear resizing.</summary>
internal static class ImageInput
{
    internal const int MaxBytes = 8 * 1024 * 1024;
    /// <summary>Side length of the fixed square RGB input for deep160-v1.</summary>
    internal const int Size = 160;
    private const int Precision = 22;
    private const int Unit = 1 << Precision;

    /// <summary>Returns normalized NHWC data. EXIF orientation is ignored and alpha is discarded.</summary>
    internal static float[] Read(byte[] bytes, CancellationToken cancellation = default)
    {
        cancellation.ThrowIfCancellationRequested();
        if (bytes.Length == 0)
        {
            throw new ImageRejected(400, "Empty image.");
        }
        if (bytes.Length > MaxBytes)
        {
            throw new ImageRejected(413, "Image exceeds 8 MiB.");
        }
        using var encoded = SKData.CreateCopy(bytes);
        using var codec = SKCodec.Create(encoded);
        if (codec is null || codec.EncodedFormat is not (SKEncodedImageFormat.Jpeg or SKEncodedImageFormat.Png))
        {
            throw new ImageRejected(415, "Expected JPEG or PNG.");
        }

        int width = codec.Info.Width, height = codec.Info.Height;
        if (width <= 0 || height <= 0 || width > 8192 || height > 8192 || (long)width * height > 16 * 1024 * 1024)
        {
            throw new ImageRejected(413, "Image dimensions exceed the limit.");
        }
        // Decode raw RGBA without EXIF transforms, profile conversion or alpha premultiplication.
        var info = new SKImageInfo(width, height, SKColorType.Rgba8888, SKAlphaType.Unpremul);
        using var bitmap = new SKBitmap(info);
        if (codec.GetPixels(info, bitmap.GetPixels()) != SKCodecResult.Success)
        {
            throw new ImageRejected(400, "Incomplete or invalid image.");
        }
        var source = bitmap.GetPixelSpan();
        // The intermediate uint8 rounding makes the order observable. Pillow 13
        // reduces the long vertical axis first for sufficiently tall inputs.
        bool verticalFirst = height > Size && 2 * width < height + Size;
        var first = Filters(verticalFirst ? height : width);
        int lines = verticalFirst ? width : height;
        var second = Filters(lines);
        int stride = verticalFirst ? bitmap.RowBytes : 4;
        int lineStep = verticalFirst ? 4 : bitmap.RowBytes;
        var intermediate = new byte[lines * Size * 3];
        for (int y = 0; y < lines; y++)
        {
            cancellation.ThrowIfCancellationRequested();
            for (int x = 0; x < Size; x++)
            {
                for (int c = 0; c < 3; c++)
                {
                    intermediate[(y * Size + x) * 3 + c] = first[x].Sample(source, y * lineStep + c, stride);
                }
            }
        }

        var tensor = new float[Size * Size * 3];
        for (int y = 0; y < Size; y++)
        {
            for (int offset = 0; offset < Size * 3; offset++)
            {
                int index = verticalFirst ? (offset / 3 * Size + y) * 3 + offset % 3 : y * Size * 3 + offset;
                tensor[index] = second[y].Sample(intermediate, offset, Size * 3) / 255f;
            }
        }
        return tensor;
    }

    private readonly record struct Filter(int Start, int[] Weights)
    {
        internal byte Sample(ReadOnlySpan<byte> pixels, int offset, int stride)
        {
            int sum = Unit / 2;
            int index = offset + Start * stride;
            foreach (int weight in Weights)
            {
                sum += pixels[index] * weight;
                index += stride;
            }
            return (byte)Math.Min(255, sum >> Precision);
        }
    }

    // Pillow widens the triangle for reduction and renormalizes at clipped edges.
    // Quantize coefficients and round each axis separately to match its 8-bit RGB path.
    private static Filter[] Filters(int length)
    {
        var filters = new Filter[Size];
        double scale = (double)length / Size;
        double radius = Math.Max(1, scale);
        for (int i = 0; i < Size; i++)
        {
            double center = (i + 0.5) * scale;
            int start = Math.Max(0, (int)(center - radius + 0.5));
            int end = Math.Min(length, (int)(center + radius + 0.5));
            var weights = new double[end - start];
            double total = 0;
            for (int j = start; j < end; j++)
            {
                double distance = Math.Abs((j - center + 0.5) * (1 / radius));
                total += weights[j - start] = Math.Max(0, 1 - distance);
            }
            filters[i] = new(start, Array.ConvertAll(weights, w => (int)(w / total * Unit + 0.5)));
        }
        return filters;
    }
}
