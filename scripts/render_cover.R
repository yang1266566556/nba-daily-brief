# Matchup magazine cover.
# Both clubs share the poster. The rest of the night sits in the scoreboard.
# Type and flat ink only. No portraits and no image APIs.

draw_cover <- function(cover, out_dir, dpi = 600) {
  if (is.null(cover)) return(invisible(NULL))
  font_serif <- "Noto Serif CJK SC"
  font_sans <- "Noto Sans CJK SC"
  ink <- cover$ink
  paper <- cover$paper
  gold <- cover$gold

  plot <- ggplot2::ggplot() +
    ggplot2::annotate("rect", xmin = -2, xmax = 102, ymin = -2, ymax = 162, fill = ink) +
    ggplot2::annotate("rect", xmin = 0, xmax = 100, ymin = 146, ymax = 160, fill = paper) +
    ggplot2::annotate(
      "text", x = 6, y = 153, label = cover$masthead,
      family = font_serif, fontface = "bold", size = 8, hjust = 0, color = ink
    ) +
    ggplot2::annotate(
      "text", x = 94, y = 153, label = cover$date_display,
      family = font_sans, size = 3.8, hjust = 1, color = ink
    ) +
    ggplot2::coord_fixed(xlim = c(0, 100), ylim = c(0, 160), expand = FALSE, clip = "off") +
    ggplot2::theme_void() +
    ggplot2::theme(
      plot.background = ggplot2::element_rect(fill = ink, color = NA),
      panel.background = ggplot2::element_rect(fill = ink, color = NA),
      plot.margin = ggplot2::margin(0, 0, 0, 0)
    )

  if (identical(cover$mode, "empty")) {
    plot <- plot +
      ggplot2::annotate(
        "text", x = 8, y = 110, label = cover$kicker,
        family = font_sans, size = 5, hjust = 0, color = gold
      ) +
      ggplot2::annotate(
        "text", x = 8, y = 90, label = cover$hero,
        family = font_serif, fontface = "bold", size = 28, hjust = 0, color = paper
      ) +
      ggplot2::annotate(
        "text", x = 8, y = 72, label = cover$deck,
        family = font_sans, size = 4, hjust = 0, color = paper
      )
  } else if (identical(cover$mode, "player")) {
    plot <- plot +
      ggplot2::annotate("rect", xmin = 0, xmax = 100, ymin = 78, ymax = 146, fill = cover$accent %||% ink) +
      ggplot2::annotate(
        "text", x = 8, y = 132, label = cover$kicker,
        family = font_sans, size = 4.5, hjust = 0, color = gold
      ) +
      ggplot2::annotate(
        "text", x = 8, y = 112, label = cover$hero,
        family = font_serif, fontface = "bold", size = 28, hjust = 0, color = paper
      ) +
      ggplot2::annotate(
        "text", x = 8, y = 96, label = cover$subject_name,
        family = font_serif, size = 7, hjust = 0, color = paper
      ) +
      ggplot2::annotate(
        "text", x = 8, y = 86, label = cover$deck,
        family = font_sans, size = 3.4, hjust = 0, color = paper
      )
  } else {
    away_ink <- if (is.null(cover$away_ink)) cover$second else cover$away_ink
    home_ink <- if (is.null(cover$home_ink)) cover$accent else cover$home_ink
    away_on <- if (is.null(cover$away_on)) paper else cover$away_on
    home_on <- if (is.null(cover$home_on)) paper else cover$home_on
    plot <- plot +
      ggplot2::annotate("rect", xmin = 0, xmax = 50, ymin = 78, ymax = 146, fill = away_ink) +
      ggplot2::annotate("rect", xmin = 50, xmax = 100, ymin = 78, ymax = 146, fill = home_ink) +
      ggplot2::annotate("rect", xmin = 49.2, xmax = 50.8, ymin = 78, ymax = 146, fill = gold) +
      ggplot2::annotate(
        "text", x = 6, y = 132, label = "客",
        family = font_sans, size = 3.2, hjust = 0, color = gold
      ) +
      ggplot2::annotate(
        "text", x = 94, y = 132, label = "主",
        family = font_sans, size = 3.2, hjust = 1, color = gold
      ) +
      ggplot2::annotate(
        "text", x = 25, y = 118, label = cover$away_zh,
        family = font_serif, size = 7.5, color = away_on
      ) +
      ggplot2::annotate(
        "text", x = 75, y = 118, label = cover$home_zh,
        family = font_serif, size = 7.5, color = home_on
      ) +
      ggplot2::annotate(
        "text", x = 25, y = 100, label = cover$away_score,
        family = font_serif, fontface = "bold", size = 18, color = away_on
      ) +
      ggplot2::annotate(
        "text", x = 75, y = 100, label = cover$home_score,
        family = font_serif, fontface = "bold", size = 18, color = home_on
      ) +
      ggplot2::annotate(
        "text", x = 25, y = 86, label = if (identical(cover$winner_side, "away")) "胜" else "",
        family = font_sans, size = 3.4, color = gold
      ) +
      ggplot2::annotate(
        "text", x = 75, y = 86, label = if (identical(cover$winner_side, "home")) "胜" else "",
        family = font_sans, size = 3.4, color = gold
      ) +
      ggplot2::annotate("rect", xmin = 0, xmax = 100, ymin = 68, ymax = 78, fill = paper) +
      ggplot2::annotate(
        "text", x = 50, y = 73, label = paste0(cover$kicker, "  ·  ", cover$hero, cover$unit, "  ·  ", cover$deck),
        family = font_sans, size = 2.9, color = ink
      )
  }

  plot <- add_scoreboard(plot, cover, font_sans, ink, paper, gold)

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

add_scoreboard <- function(plot, cover, font_sans, ink, paper, gold) {
  games <- cover$slate_games
  if (is.null(games) || length(games) == 0) return(plot)
  n <- length(games)
  cols <- if (n > 10) 3 else 2
  rows <- ceiling(n / cols)
  plot <- plot +
    ggplot2::annotate("rect", xmin = 0, xmax = 100, ymin = 0, ymax = 68, fill = paper) +
    ggplot2::annotate(
      "text", x = 6, y = 62, label = cover$slate_title,
      family = font_sans, fontface = "bold", size = 3.3, hjust = 0, color = ink
    )
  top <- 54
  bottom <- 8
  span <- if (rows <= 1) 10 else (top - bottom) / (rows - 1)
  col_w <- 100 / cols
  for (i in seq_len(n)) {
    game <- games[[i]]
    col <- (i - 1) %% cols
    row <- (i - 1) %/% cols
    x <- 5 + col * col_w
    y <- top - row * span
    featured <- isTRUE(game$featured)
    plot <- plot +
      ggplot2::annotate(
        "rect", xmin = x, xmax = x + 2.1, ymin = y - 1.15, ymax = y + 1.15,
        fill = game$away_ink
      ) +
      ggplot2::annotate(
        "rect", xmin = x + 2.4, xmax = x + 4.5, ymin = y - 1.15, ymax = y + 1.15,
        fill = game$home_ink
      ) +
      ggplot2::annotate(
        "text", x = x + 6, y = y,
        label = paste0(
          if (featured) "封面  " else "",
          game$away_zh, " ", game$away_score, "   ",
          game$home_zh, " ", game$home_score
        ),
        family = font_sans, size = 2.55, hjust = 0, color = ink,
        fontface = if (featured) "bold" else "plain"
      )
  }
  plot
}

`%||%` <- function(x, y) if (is.null(x) || length(x) == 0) y else x
