# Cinematic magazine cover for the lead story only.
# Masthead, one headline, both clubs' names and scores, and a half-court arc.
# The rest of the night stays in the issue, not on this page.
# No portraits and no image APIs.

draw_cover <- function(cover, out_dir, dpi = 600) {
  if (is.null(cover)) return(invisible(NULL))
  font_serif <- "Noto Serif CJK SC"
  font_sans <- "Noto Sans CJK SC"
  ink <- cover$ink
  paper <- cover$paper
  gold <- cover$gold
  away_ink <- if (is.null(cover$away_ink) || !nzchar(cover$away_ink)) gold else cover$away_ink
  home_ink <- if (is.null(cover$home_ink) || !nzchar(cover$home_ink)) gold else cover$home_ink

  court <- cover_court(50, 16, 1.05)
  dots <- expand.grid(x = seq(8, 94, by = 2.4), y = seq(6, 48, by = 2.4))

  plot <- ggplot2::ggplot() +
    ggplot2::annotate("rect", xmin = -2, xmax = 102, ymin = -2, ymax = 152, fill = ink) +
    ggplot2::annotate("rect", xmin = 0, xmax = 1.6, ymin = 76, ymax = 152, fill = away_ink) +
    ggplot2::annotate("rect", xmin = 0, xmax = 1.6, ymin = -2, ymax = 76, fill = home_ink) +
    ggplot2::annotate("rect", xmin = 1.6, xmax = 100, ymin = 136, ymax = 150, fill = paper) +
    ggplot2::geom_point(
      data = dots, ggplot2::aes(x, y),
      color = paper, size = 0.35, alpha = 0.22, inherit.aes = FALSE
    ) +
    ggplot2::geom_path(
      data = court, ggplot2::aes(x, y, group = group),
      color = paper, linewidth = 0.7, lineend = "round", inherit.aes = FALSE
    ) +
    ggplot2::annotate(
      "text", x = 8, y = 143, label = cover$masthead,
      family = font_serif, fontface = "bold", size = 9, hjust = 0, color = ink
    ) +
    ggplot2::annotate(
      "text", x = 94, y = 143, label = cover$date_display,
      family = font_sans, size = 4.2, hjust = 1, color = ink
    ) +
    ggplot2::annotate(
      "text", x = 8, y = 126, label = cover$kicker,
      family = font_sans, size = 5, hjust = 0, color = gold
    ) +
    ggplot2::annotate(
      "text", x = 8, y = 108, label = cover$hero,
      family = font_serif, fontface = "bold", size = 36, hjust = 0, color = paper
    ) +
    ggplot2::annotate(
      "text", x = 8, y = 90, label = cover$unit,
      family = font_serif, size = 12, hjust = 0, color = paper
    ) +
    ggplot2::annotate("segment", x = 8, xend = 24, y = 84, yend = 84, color = away_ink, linewidth = 1.3) +
    ggplot2::annotate("segment", x = 24, xend = 42, y = 84, yend = 84, color = home_ink, linewidth = 1.3) +
    ggplot2::coord_fixed(xlim = c(0, 100), ylim = c(0, 150), expand = FALSE, clip = "off") +
    ggplot2::theme_void() +
    ggplot2::theme(
      plot.background = ggplot2::element_rect(fill = ink, color = NA),
      panel.background = ggplot2::element_rect(fill = ink, color = NA),
      plot.margin = ggplot2::margin(0, 0, 0, 0)
    )

  if (identical(cover$mode, "player")) {
    plot <- plot +
      ggplot2::annotate(
        "text", x = 8, y = 72, label = cover$subject_name,
        family = font_serif, size = 8, hjust = 0, color = paper
      ) +
      ggplot2::annotate(
        "text", x = 8, y = 64, label = cover$deck,
        family = font_sans, size = 3.6, hjust = 0, color = gold
      )
  } else if (!identical(cover$mode, "empty")) {
    plot <- plot +
      ggplot2::annotate("rect", xmin = 8, xmax = 11.2, ymin = 72.2, ymax = 75.6, fill = away_ink) +
      ggplot2::annotate(
        "text", x = 13, y = 74, label = cover$away_zh,
        family = font_serif, size = 7, hjust = 0, color = paper
      ) +
      ggplot2::annotate(
        "text", x = 78, y = 74, label = cover$away_score,
        family = font_serif, fontface = "bold", size = 12, hjust = 1, color = paper
      ) +
      ggplot2::annotate("rect", xmin = 8, xmax = 11.2, ymin = 62.2, ymax = 65.6, fill = home_ink) +
      ggplot2::annotate(
        "text", x = 13, y = 64, label = cover$home_zh,
        family = font_serif, size = 7, hjust = 0, color = paper
      ) +
      ggplot2::annotate(
        "text", x = 78, y = 64, label = cover$home_score,
        family = font_serif, fontface = "bold", size = 12, hjust = 1, color = paper
      ) +
      ggplot2::annotate(
        "text", x = 8, y = 54, label = cover$deck,
        family = font_sans, size = 3.8, hjust = 0, color = gold
      )
  } else {
    plot <- plot +
      ggplot2::annotate(
        "text", x = 8, y = 70, label = cover$deck,
        family = font_sans, size = 4, hjust = 0, color = gold
      )
  }

  plot <- plot +
    ggplot2::annotate(
      "text", x = 8, y = 6, label = paste0(cover$date_display, "   ", cover$masthead),
      family = font_sans, size = 2.8, hjust = 0, color = paper
    )

  png_path <- file.path(out_dir, "cover.png")
  pdf_path <- file.path(out_dir, "cover.pdf")
  save_academic_plot(plot, png_path, width_mm = 180, height_mm = 270, dpi = dpi, background = ink)
  ggplot2::ggsave(
    filename = pdf_path, plot = plot,
    width = 180, height = 270, units = "mm",
    device = grDevices::cairo_pdf, bg = ink
  )
  invisible(png_path)
}

cover_court <- function(origin_x, origin_y, scale) {
  bx <- origin_x
  by <- origin_y
  base_y <- by - 5.25 * scale
  ft_y <- by + 13.75 * scale
  three_r <- 23.75 * scale
  corner_x <- 22 * scale
  ra_r <- 4 * scale
  lane <- 8 * scale
  break_dy <- sqrt(three_r^2 - corner_x^2)
  left_ang <- atan2(break_dy, -corner_x)
  right_ang <- atan2(break_dy, corner_x)
  ang <- seq(left_ang, right_ang, length.out = 80)
  ra <- seq(0, pi, length.out = 30)
  path <- function(x, y, group) data.frame(x = x, y = y, group = group)
  rbind(
    path(c(bx - 25 * scale, bx + 25 * scale), c(base_y, base_y), "baseline"),
    path(
      c(bx - lane, bx + lane, bx + lane, bx - lane, bx - lane),
      c(base_y, base_y, ft_y, ft_y, base_y),
      "lane"
    ),
    path(c(bx - corner_x, bx - corner_x), c(base_y, by + break_dy), "corner_l"),
    path(c(bx + corner_x, bx + corner_x), c(base_y, by + break_dy), "corner_r"),
    path(bx + three_r * cos(ang), by + three_r * sin(ang), "arc"),
    path(bx + ra_r * cos(ra), by + ra_r * sin(ra), "ra"),
    path(c(bx - 3 * scale, bx + 3 * scale), c(by - 1.2 * scale, by - 1.2 * scale), "backboard")
  )
}
