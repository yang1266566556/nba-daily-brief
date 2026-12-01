# Vendored from the public skill:
# https://github.com/yang1266566556/prototypes/blob/main/skills/r-academic-plots/scripts/academic_plot_helpers.R
# Reusable theme, palettes, heatmap constructor, and exporter only.
# No private book code and no machine-specific paths.

academic_palettes <- list(
  cassatt = c(
    "#B1615C", "#D88782", "#E3ABA7", "#EDD7D9",
    "#C9C9DD", "#9D9DC7", "#8282AA", "#5A5A83"
  ),
  hiroshige = c(
    "#E76254", "#EF8A47", "#F7AA58", "#FFD06F", "#FFE6B7",
    "#AADCE0", "#72BCD4", "#528FAD", "#376795", "#1E466E"
  ),
  rdbu = c(
    "#053061", "#2166AC", "#4393C3", "#92C5DE", "#D1E5F0",
    "#F7F7F7", "#FDDBC7", "#F4A582", "#D6604D", "#B2182B", "#67001F"
  ),
  bluegreen = c(
    "#F7FCFD", "#E5F5F9", "#CCECE6", "#99D8C9", "#66C2A4",
    "#41AE76", "#238B45", "#006D2C", "#00441B"
  ),
  `okabe-ito` = c(
    "#0072B2", "#E69F00", "#009E73", "#D55E00",
    "#CC79A7", "#56B4E9", "#F0E442", "#000000"
  )
)

academic_palette <- function(name = "cassatt", n = 256L, reverse = FALSE) {
  if (!name %in% names(academic_palettes)) {
    stop("Unknown palette: ", name, call. = FALSE)
  }
  met_name <- unname(c(cassatt = "Cassatt1", hiroshige = "Hiroshige")[name])
  colors <- if (!is.na(met_name) && requireNamespace("MetBrewer", quietly = TRUE)) {
    MetBrewer::met.brewer(met_name, type = "continuous")
  } else {
    academic_palettes[[name]]
  }
  if (isTRUE(reverse)) colors <- rev(colors)
  if (name == "okabe-ito") return(rep(colors, length.out = n))
  grDevices::colorRampPalette(colors)(n)
}

theme_academic <- function(base_size = 9, base_family = "sans", grid = FALSE) {
  if (!requireNamespace("ggplot2", quietly = TRUE)) {
    stop("Package 'ggplot2' is required. Install it manually, then rerun.", call. = FALSE)
  }

  grid_element <- if (isTRUE(grid)) {
    ggplot2::element_line(color = "#D9D9D9", linewidth = 0.25)
  } else {
    ggplot2::element_blank()
  }

  ggplot2::theme_classic(base_size = base_size, base_family = base_family) +
    ggplot2::theme(
      text = ggplot2::element_text(color = "#111111"),
      axis.text = ggplot2::element_text(color = "#111111"),
      axis.title = ggplot2::element_text(color = "#111111"),
      axis.line = ggplot2::element_line(color = "#222222", linewidth = 0.35),
      axis.ticks = ggplot2::element_line(color = "#222222", linewidth = 0.35),
      panel.grid.major = grid_element,
      panel.grid.minor = ggplot2::element_blank(),
      panel.background = ggplot2::element_rect(fill = "white", color = NA),
      plot.background = ggplot2::element_rect(fill = "white", color = NA),
      legend.background = ggplot2::element_blank(),
      legend.key = ggplot2::element_blank(),
      strip.background = ggplot2::element_blank(),
      strip.text = ggplot2::element_text(color = "#111111", face = "bold"),
      plot.title = ggplot2::element_blank(),
      plot.subtitle = ggplot2::element_blank(),
      plot.caption = ggplot2::element_blank(),
      plot.tag = ggplot2::element_blank()
    )
}

strip_figure_context <- function(plot) {
  plot +
    ggplot2::labs(title = NULL, subtitle = NULL, caption = NULL, tag = NULL) +
    ggplot2::theme(
      plot.title = ggplot2::element_blank(),
      plot.subtitle = ggplot2::element_blank(),
      plot.caption = ggplot2::element_blank(),
      plot.tag = ggplot2::element_blank()
    )
}

add_figure_context <- function(
    plot,
    title,
    subtitle = NULL,
    caption = NULL,
    tag = NULL,
    base_size = 9) {
  plot +
    ggplot2::labs(title = title, subtitle = subtitle, caption = caption, tag = tag) +
    ggplot2::theme(
      plot.title = ggplot2::element_text(
        color = "#111111", face = "bold", size = base_size + 2,
        hjust = 0, margin = ggplot2::margin(b = 3)
      ),
      plot.subtitle = ggplot2::element_text(
        color = "#3F3F3F", size = base_size,
        hjust = 0, margin = ggplot2::margin(b = 6)
      ),
      plot.caption = ggplot2::element_text(
        color = "#595959", size = max(base_size - 1, 6),
        hjust = 0, margin = ggplot2::margin(t = 5)
      ),
      plot.tag = ggplot2::element_text(
        color = "#111111", face = "bold", size = base_size + 1
      )
    )
}

plot_academic_heatmap <- function(
    data,
    x,
    y,
    fill,
    palette = "cassatt",
    midpoint = NULL,
    border_color = NA,
    border_width = 0.15,
    legend_title = NULL,
    base_size = 9,
    x_angle = 45,
    fixed = FALSE,
    reverse = FALSE) {
  if (!requireNamespace("ggplot2", quietly = TRUE)) {
    stop("Package 'ggplot2' is required. Install it manually, then rerun.", call. = FALSE)
  }
  missing_columns <- setdiff(c(x, y, fill), names(data))
  if (length(missing_columns)) {
    stop("Missing columns: ", paste(missing_columns, collapse = ", "), call. = FALSE)
  }

  colors <- academic_palette(palette, 256L, reverse = reverse)
  plot <- ggplot2::ggplot(
    data,
    ggplot2::aes(x = .data[[x]], y = .data[[y]], fill = .data[[fill]])
  ) +
    ggplot2::geom_tile(color = border_color, linewidth = border_width) +
    ggplot2::scale_x_discrete(expand = c(0, 0)) +
    ggplot2::scale_y_discrete(expand = c(0, 0)) +
    ggplot2::labs(
      x = NULL, y = NULL, fill = legend_title,
      title = NULL, subtitle = NULL, caption = NULL, tag = NULL
    ) +
    theme_academic(base_size = base_size) +
    ggplot2::theme(
      axis.line = ggplot2::element_blank(),
      axis.ticks = ggplot2::element_blank(),
      axis.text.x = ggplot2::element_text(
        angle = x_angle, hjust = if (x_angle == 0) 0.5 else 1, vjust = 1
      ),
      legend.position = "right"
    )

  if (!is.null(midpoint)) {
    limit <- max(abs(data[[fill]] - midpoint), na.rm = TRUE)
    plot <- plot + ggplot2::scale_fill_gradientn(
      colors = colors,
      values = scales::rescale(c(midpoint - limit, midpoint, midpoint + limit)),
      limits = c(midpoint - limit, midpoint + limit),
      na.value = "white"
    )
  } else {
    plot <- plot + ggplot2::scale_fill_gradientn(colors = colors, na.value = "white")
  }

  if (isTRUE(fixed)) plot <- plot + ggplot2::coord_fixed()
  strip_figure_context(plot)
}

save_academic_plot <- function(
    plot,
    filename,
    width_mm = 178,
    height_mm = 110,
    dpi = 600,
    background = "white") {
  if (!requireNamespace("ggplot2", quietly = TRUE)) {
    stop("Package 'ggplot2' is required. Install it manually, then rerun.", call. = FALSE)
  }
  dir.create(dirname(filename), recursive = TRUE, showWarnings = FALSE)
  device <- if (grepl("\\.png$", filename, ignore.case = TRUE) &&
                requireNamespace("ragg", quietly = TRUE)) {
    ragg::agg_png
  } else {
    NULL
  }
  ggplot2::ggsave(
    filename = filename,
    plot = plot,
    width = width_mm,
    height = height_mm,
    units = "mm",
    dpi = dpi,
    bg = background,
    device = device
  )
  invisible(normalizePath(filename, winslash = "/", mustWork = FALSE))
}
