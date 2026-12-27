"""Slovak figures for the standalone CNN assignment, rendered without a display."""

from pathlib import Path

import numpy as np
from matplotlib import colormaps
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MaxNLocator, PercentFormatter
from PIL import Image, ImageDraw, ImageFont, ImageOps

NAMES = {
    "cane": "Pes",
    "cavallo": "Kôň",
    "elefante": "Slon",
    "farfalla": "Motýľ",
    "gallina": "Sliepka",
    "gatto": "Mačka",
    "mucca": "Krava",
    "pecora": "Ovca",
    "ragno": "Pavúk",
    "scoiattolo": "Veverica",
}

INK = "#14334a"
TEAL = "#00796d"
ORANGE = "#bb4b14"


def curves(history: list[dict], best: int, path: Path) -> None:
    """Plot all observed epochs. The dashed marker identifies the retained weights."""
    epochs = np.arange(1, len(history) + 1)
    fig = Figure(figsize=(10.5, 3.8), layout="constrained")
    for ax, metric, title in zip(
        fig.subplots(1, 2),
        ("accuracy", "loss"),
        ("Presnosť", "Kategorická krížová entropia"),
        strict=True,
    ):
        ax.set_title(title, loc="left", fontweight="bold", color=INK)
        ax.axvline(best + 1, color="#829aaa", ls="--", lw=1.5, label=f"Výber: {best + 1}. epocha")
        for prefix, color, name in (("", INK, "Tréning"), ("val_", TEAL, "Validácia")):
            values = [row[prefix + metric] for row in history]
            ax.plot(epochs, values, "o-", color=color, label=name, markersize=4, lw=2)
        ax.scatter(best + 1, history[best]["val_" + metric], s=85, color=ORANGE, zorder=4)
        if metric == "accuracy":
            ax.set_ylim(0, 1)
            ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=8))
        ax.set_xlabel("Epocha")
        ax.spines[:].set_visible(False)
        ax.grid(axis="y", alpha=0.25)
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.15),
            ncol=3,
            fontsize=8,
            frameon=False,
            handlelength=1.5,
        )
    fig.savefig(path, dpi=200)


def matrix(counts: np.ndarray, path: Path) -> None:
    """Annotate raw counts and name the axes so class imbalance stays visible."""
    fig = Figure(figsize=(8, 7), layout="constrained")
    ax = fig.subplots()
    palette = colormaps["BuGn"]
    ax.imshow(counts, cmap=palette, vmin=0, vmax=counts.max())
    for i, j in np.ndindex(counts.shape):
        count = int(counts[i, j])
        ax.text(
            j,
            i,
            str(count),
            ha="center",
            va="center",
            fontsize=11,
            color="white" if count > 0.62 * counts.max() else INK,
            fontweight="bold" if i == j else "normal",
        )
    ax.set_xticks(range(len(NAMES)), NAMES.values(), rotation=35, ha="right")
    ax.set_yticks(range(len(NAMES)), NAMES.values())
    ax.set_xlabel("Predikovaná trieda", color=INK, fontweight="bold")
    ax.set_ylabel("Skutočná trieda", color=INK, fontweight="bold")
    ax.tick_params(length=0, pad=6)
    ax.spines[:].set_visible(False)
    fig.savefig(path, dpi=180)


def compare_recall(recall: dict[str, dict[str, float]], path: Path) -> None:
    """Compare per-class recall in percent on one shared scale, preserving class order."""
    names = list(recall["cane"])
    values = np.array([[recall[key][name] for name in names] for key in NAMES])
    fig = Figure(figsize=(8, 5.3), layout="constrained")
    ax = fig.subplots()
    ax.imshow(values, aspect="auto", vmin=0, vmax=1, cmap="BuGn")
    for i, j in np.ndindex(values.shape):
        ax.text(
            j,
            i,
            f"{values[i, j]:.1%}".replace(".", ","),
            ha="center",
            va="center",
            color="white" if values[i, j] >= 0.65 else INK,
            weight="bold" if values[i, j] == values[i].max() else "normal",
        )
    ax.set_xticks(range(len(names)), names)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(NAMES)), NAMES.values())
    ax.tick_params(length=0, pad=8, colors=INK)
    ax.spines[:].set_visible(False)
    ax.set_title("Podiel správne rozpoznaných snímok v každej triede", color=INK, pad=14)
    fig.savefig(path, dpi=180)


def network(model, path: Path) -> None:
    """Derive block widths, tensor dimensions and parameter counts from the trained model."""
    fig = Figure(figsize=(10, 4.7))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.axis("off")
    groups = []
    blocks = sum(layer.name.startswith("conv") for layer in model.layers)
    for i in range(1, blocks + 1):
        conv = model.get_layer(f"conv{i}")
        layers = [model.get_layer(f"{prefix}{i}") for prefix in ("conv", "bn", "relu", "pool")]
        groups.append(
            (
                f"Konvolučný blok {i}",
                f"{conv.filters} filtrov 3 × 3   →   BN   →   ReLU   →   MaxPool",
                layers,
            )
        )
    pooled = any(layer.name == "gap" for layer in model.layers)
    reduction = model.get_layer("gap" if pooled else "flatten")
    operation = "Priemer 6 × 6" if pooled else "Flatten"
    groups.append(
        (
            "Úprava tvaru",
            f"{operation}   →   Dropout ({model.get_layer('dropout').rate:.0%})",
            [reduction, model.get_layer("dropout")],
        )
    )
    groups.append(
        (
            "Klasifikácia",
            f"Dense {model.get_layer('dense').units} + ReLU   →   Softmax",
            [model.get_layer("dense"), model.get_layer("probabilities")],
        )
    )
    if (
        sum(layer.count_params() for _, _, layers in groups for layer in layers)
        != model.count_params()
    ):
        raise ValueError("Update the architecture diagram for the new model")
    for x, label in ((0.04, "VRSTVY"), (0.25, "OPERÁCIE"), (0.65, "VÝSTUP"), (0.85, "PARAMETRE")):
        ax.text(x, 0.94, label, fontsize=10, color=TEAL, weight="bold")
    for i, (name, detail, layers) in enumerate(groups):
        y = 0.84 - 0.6 * i / (len(groups) - 1)
        ax.add_patch(
            FancyBboxPatch(
                (0.025, y - 0.052),
                0.95,
                0.104,
                boxstyle="round,pad=0.006",
                linewidth=0,
                facecolor="#e6f4f1" if i < blocks else "#eaf0f6",
            )
        )
        shape = " × ".join(str(n) for n in layers[-1].output.shape[1:])
        parameters = sum(layer.count_params() for layer in layers)
        for x, text in (
            (0.04, name),
            (0.25, detail),
            (0.65, shape),
            (0.85, f"{parameters:,}".replace(",", " ")),
        ):
            ax.text(
                x,
                y,
                text,
                fontsize=10,
                color=INK,
                va="center",
                weight="bold" if x == 0.04 else "normal",
            )
    ax.text(
        0.04,
        0.11,
        f"Vstup: {model.input_shape[1]} × {model.input_shape[2]} × 3 (RGB)"
        "     •     BN = dávková normalizácia     •     MaxPool = maximum z okna 2 × 2",
        color=INK,
    )
    description = (
        "Rozmery výstupu sú v poradí výška × šírka × kanály. Pri vektore uvádzame počet prvkov."
    )
    if any(layer.name == "flip" for layer in model.layers):
        description = "Iba pri tréningu pred prvým blokom: náhodné vodorovné zrkadlenie (50 %)."
    ax.text(
        0.04,
        0.045,
        description,
        color=INK,
    )
    fig.savefig(path, dpi=180)


def overlay(source: Path, truth: str, predicted: str, probability: float, path: Path) -> None:
    """Draw the prediction and dataset label inside the image without obscuring pixels."""
    from matplotlib.font_manager import findfont

    with Image.open(source) as image:
        rgb = image.convert("RGB")
        rgb = rgb.resize((560, round(560 * rgb.height / rgb.width)), Image.Resampling.LANCZOS)
    # Some animals occupy only the bottom edge of the frame. Keep the whole photo visible.
    rgb = ImageOps.expand(rgb, border=(0, 0, 0, 70), fill="#102d41")
    draw = ImageDraw.Draw(rgb)
    font = ImageFont.truetype(findfont("DejaVu Sans"), 21)
    draw.text(
        (14, rgb.height - 64),
        f"Predikcia: {NAMES[predicted]} ({probability * 100:.1f} %)".replace(".", ","),
        fill="white",
        font=font,
    )
    draw.text((14, rgb.height - 34), f"Trieda v dátach: {NAMES[truth]}", fill="#b4ede5", font=font)
    rgb.save(path)
