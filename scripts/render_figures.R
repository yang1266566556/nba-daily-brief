# Render the daily figure menu.
# Titles and captions come from figure_plan.json. This file does not invent data
# and does not install packages.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 1) {
  stop("Usage: Rscript scripts/render_figures.R path/to/figure_plan.json", call. = FALSE)
}

if (!requireNamespace("ggplot2", quietly = TRUE)) {
  stop("Package ggplot2 is required. Install it manually, then rerun.", call. = FALSE)
}
if (!requireNamespace("jsonlite", quietly = TRUE)) {
  stop("Package jsonlite is required. Install it manually, then rerun.", call. = FALSE)
}
if (!requireNamespace("scales", quietly = TRUE)) {
  stop("Package scales is required. Install it manually, then rerun.", call. = FALSE)
}

script_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
script_path <- sub("^--file=", "", script_arg[[1]])
repo <- normalizePath(file.path(dirname(script_path), ".."))
source(file.path(repo, "scripts", "academic_plot_helpers.R"))
source(file.path(repo, "scripts", "render_cover.R"))

`%||%` <- function(x, y) if (is.null(x) || length(x) == 0) y else x

plan <- jsonlite::fromJSON(args[[1]], simplifyVector = FALSE)
FONT <- plan$font_family %||% "Noto Sans CJK SC"
if (!nzchar(FONT)) FONT <- "sans"
DPI <- plan$dpi %||% 600
fig_dir <- plan$figures_dir
dir.create(fig_dir, recursive = TRUE, showWarnings = FALSE)
plan_dir <- dirname(normalizePath(args[[1]]))

read_table <- function(csv_name) {
  path <- file.path(plan_dir, csv_name)
  utils::read.csv(path, stringsAsFactors = FALSE, check.names = FALSE, fileEncoding = "UTF-8")
}

force_family <- function(plot) {
  # Do not reset axis.text here. Plots that blank the axes, such as the
  # assist diagram, would otherwise get the player-position scale back.
  plot + ggplot2::theme(
    text = ggplot2::element_text(family = FONT, color = "#111111"),
    legend.text = ggplot2::element_text(family = FONT, color = "#111111"),
    legend.title = ggplot2::element_text(family = FONT, color = "#111111"),
    strip.text = ggplot2::element_text(family = FONT, face = "bold", color = "#111111"),
    plot.title = ggplot2::element_text(family = FONT, face = "bold", color = "#111111", size = 11, hjust = 0),
    plot.subtitle = ggplot2::element_text(family = FONT, color = "#3F3F3F", size = 9, hjust = 0),
    plot.caption = ggplot2::element_text(family = FONT, color = "#595959", size = 7.5, hjust = 0)
  )
}

save_pair <- function(plot, stem, width_mm, height_mm, title, subtitle, caption) {
  clean <- strip_figure_context(force_family(plot))
  annotated <- force_family(add_figure_context(
    clean,
    title = title,
    subtitle = if (nzchar(subtitle)) subtitle else NULL,
    caption = if (nzchar(caption)) caption else NULL
  ))
  specs <- list(
    list(plot = clean, height = height_mm, tag = "-clean"),
    list(plot = annotated, height = height_mm + 24, tag = "-annotated")
  )
  for (spec in specs) {
    save_academic_plot(
      spec$plot,
      file.path(fig_dir, paste0(stem, spec$tag, ".png")),
      width_mm = width_mm,
      height_mm = spec$height,
      dpi = DPI,
      background = "white"
    )
    ggplot2::ggsave(
      filename = file.path(fig_dir, paste0(stem, spec$tag, ".pdf")),
      plot = spec$plot,
      width = width_mm,
      height = spec$height,
      units = "mm",
      device = grDevices::cairo_pdf,
      bg = "white"
    )
  }
}

as_factor <- function(values, levels, top_first = FALSE) {
  ordered <- unlist(levels)
  if (isTRUE(top_first)) ordered <- rev(ordered)
  factor(values, levels = ordered)
}

two_colors <- function(labels) {
  palette <- academic_palette("okabe-ito", 8)
  stats::setNames(palette[seq_along(labels)], labels)
}

draw_heatmap <- function(spec, df, x, y, fill) {
  df[[x]] <- as_factor(df[[x]], spec$x_order, FALSE)
  df[[y]] <- as_factor(df[[y]], spec$y_order, TRUE)
  df <- df[!is.na(df[[x]]) & !is.na(df[[y]]) & !is.na(df[[fill]]), , drop = FALSE]
  border <- spec$border_width %||% 0.08
  plot_academic_heatmap(
    df,
    x = x,
    y = y,
    fill = fill,
    palette = spec$palette %||% "cassatt",
    midpoint = spec$midpoint,
    border_width = border,
    border_color = if (border <= 0) NA else "#F2F2F2",
    legend_title = spec$legend,
    x_angle = if (length(unique(df[[x]])) <= 6) 0 else 40,
    fixed = isTRUE(spec$fixed),
    base_size = 8
  )
}

court_paths <- function(court) {
  bx <- court$basket_x
  by <- court$basket_y
  base_y <- by + court$baseline_dy
  ft_y <- by + court$ft_dy
  break_dy <- sqrt(court$three_r^2 - court$corner_x^2)
  top <- court$ylim
  left_ang <- atan2(break_dy, -court$corner_x)
  right_ang <- atan2(break_dy, court$corner_x)
  ang <- seq(left_ang, right_ang, length.out = 80)
  ra <- seq(0, pi, length.out = 40)
  path <- function(x, y, group) data.frame(x = x, y = y, group = group)
  rbind(
    path(c(0, 50), c(base_y, base_y), "baseline"),
    path(c(0, 0), c(base_y, top), "sideline_l"),
    path(c(50, 50), c(base_y, top), "sideline_r"),
    path(
      c(bx - court$lane_half_w, bx + court$lane_half_w, bx + court$lane_half_w, bx - court$lane_half_w, bx - court$lane_half_w),
      c(base_y, base_y, ft_y, ft_y, base_y),
      "lane"
    ),
    path(c(bx - court$lane_half_w, bx + court$lane_half_w), c(ft_y, ft_y), "ft"),
    path(c(bx - court$corner_x, bx - court$corner_x), c(base_y, by + break_dy), "corner_l"),
    path(c(bx + court$corner_x, bx + court$corner_x), c(base_y, by + break_dy), "corner_r"),
    path(bx + court$three_r * cos(ang), by + court$three_r * sin(ang), "arc"),
    path(bx + court$ra_r * cos(ra), by + court$ra_r * sin(ra), "ra"),
    path(c(bx - 3, bx + 3), c(by - 1.25, by - 1.25), "backboard")
  )
}

render_one <- function(spec) {
  df <- read_table(spec$csv)
  width <- spec$width_mm %||% 178
  height <- spec$height_mm %||% 110
  plot <- switch(
    spec$id,
    point_diff = {
      df$label <- factor(df$label, levels = df$label[order(df$margin, df$label)])
      ggplot2::ggplot(df, ggplot2::aes(label, margin, fill = result)) +
        ggplot2::geom_col(width = 0.72) +
        ggplot2::geom_hline(yintercept = 0, linewidth = 0.3) +
        ggplot2::coord_flip() +
        ggplot2::scale_fill_manual(values = c("主队胜" = "#0072B2", "客队胜" = "#D55E00", "平局" = "#BDBDBD")) +
        theme_academic(base_size = 8, base_family = FONT, grid = TRUE) +
        ggplot2::labs(x = NULL, y = "主队分差", fill = NULL)
    },
    usage_ts = {
      quiet <- df[df$highlight == 0, , drop = FALSE]
      marked <- df[df$highlight == 1, , drop = FALSE]
      named <- df[df$label == 1, , drop = FALSE]
      ggplot2::ggplot(df, ggplot2::aes(usg, ts)) +
        ggplot2::geom_hline(yintercept = spec$ts_median, linewidth = 0.3, color = "#666666") +
        ggplot2::geom_vline(xintercept = spec$usg_median, linewidth = 0.3, color = "#666666") +
        ggplot2::geom_point(data = quiet, ggplot2::aes(size = minutes), color = "#5A5A83", alpha = 0.9) +
        ggplot2::geom_point(data = marked, ggplot2::aes(size = minutes), color = "#B1615C") +
        ggplot2::geom_text(
          data = named, ggplot2::aes(label = player),
          family = FONT, size = 2.3, hjust = 0, nudge_x = 0.004,
          check_overlap = TRUE, color = "#111111"
        ) +
        ggplot2::scale_x_continuous(labels = function(x) paste0(round(x * 100), "%")) +
        ggplot2::scale_y_continuous(labels = function(x) paste0(round(x * 100), "%")) +
        ggplot2::scale_size_continuous(range = c(1.3, 4.4), name = "分钟") +
        theme_academic(base_size = 8, base_family = FONT, grid = TRUE) +
        ggplot2::labs(x = "使用率", y = "真实命中率")
    },
    shot_hotspot = {
      court <- spec$court
      paths <- court_paths(court)
      base_y <- court$basket_y + court$baseline_dy
      ggplot2::ggplot() +
        ggplot2::geom_bin2d(
          data = df, ggplot2::aes(x, y),
          binwidth = c(2, 2), color = "white", linewidth = 0.05
        ) +
        ggplot2::geom_path(
          data = paths, ggplot2::aes(x, y, group = group),
          color = "#4D4D4D", linewidth = 0.25, inherit.aes = FALSE
        ) +
        ggplot2::geom_point(
          data = data.frame(x = court$basket_x, y = court$basket_y),
          ggplot2::aes(x, y), shape = 1, size = 1.4, color = "#222222"
        ) +
        ggplot2::scale_fill_gradientn(colors = academic_palette("bluegreen", 256), name = "出手") +
        ggplot2::coord_fixed(
          xlim = c(-1, 51), ylim = c(base_y - 1, court$ylim), expand = FALSE, clip = "off"
        ) +
        ggplot2::facet_wrap(~team_zh) +
        theme_academic(base_size = 8, base_family = FONT) +
        ggplot2::theme(axis.text = ggplot2::element_blank(), axis.ticks = ggplot2::element_blank(), axis.title = ggplot2::element_blank())
    },
    zone_efficiency = draw_heatmap(spec, df, "zone", "team", "diff_pp"),
    four_factors = {
      df$factor <- factor(df$factor, levels = unique(df$factor))
      ggplot2::ggplot(df, ggplot2::aes(team, value, fill = team)) +
        ggplot2::geom_col(width = 0.7) +
        ggplot2::geom_hline(ggplot2::aes(yintercept = baseline), linewidth = 0.35, color = "#222222") +
        ggplot2::facet_wrap(~factor, scales = "free_y", nrow = 1) +
        ggplot2::scale_fill_manual(values = two_colors(unique(df$team))) +
        theme_academic(base_size = 8, base_family = FONT, grid = TRUE) +
        ggplot2::theme(legend.position = "none") +
        ggplot2::labs(x = NULL, y = NULL)
    },
    quarter_heat = draw_heatmap(spec, df, "quarter", "team", "points"),
    lead_tracker = {
      ggplot2::ggplot(df, ggplot2::aes(elapsed_min, margin)) +
        ggplot2::geom_hline(yintercept = 0, linewidth = 0.3, color = "#222222") +
        ggplot2::geom_line(linewidth = 0.55, color = "#1E466E") +
        theme_academic(base_size = 8, base_family = FONT, grid = TRUE) +
        ggplot2::labs(x = "比赛分钟", y = "主队分差")
    },
    assist_links = {
      passers <- unique(df$passer)
      scorers <- unique(df$scorer)
      df$y <- match(df$passer, passers)
      df$yend <- match(df$scorer, scorers)
      left <- data.frame(name = passers, y = seq_along(passers))
      right <- data.frame(name = scorers, y = seq_along(scorers))
      ggplot2::ggplot(df) +
        ggplot2::geom_segment(
          ggplot2::aes(x = 1, xend = 2, y = y, yend = yend, linewidth = assists),
          color = "#376795", alpha = 0.8
        ) +
        ggplot2::geom_text(data = left, ggplot2::aes(x = 0.96, y = y, label = name), family = FONT, size = 2.5, hjust = 1) +
        ggplot2::geom_text(data = right, ggplot2::aes(x = 2.04, y = y, label = name), family = FONT, size = 2.5, hjust = 0) +
        ggplot2::scale_linewidth_continuous(range = c(0.3, 1.5), name = "次数") +
        ggplot2::scale_x_continuous(limits = c(0.15, 2.85), expand = c(0, 0)) +
        theme_academic(base_size = 8, base_family = FONT) +
        ggplot2::theme(
          axis.text = ggplot2::element_blank(),
          axis.line = ggplot2::element_blank(),
          axis.ticks = ggplot2::element_blank(),
          axis.title = ggplot2::element_blank()
        )
    },
    minutes_load = {
      df$player <- factor(df$player, levels = df$player[order(df$minutes, df$player)])
      ggplot2::ggplot(df, ggplot2::aes(player, minutes, fill = role)) +
        ggplot2::geom_col(width = 0.72) +
        ggplot2::coord_flip() +
        ggplot2::scale_fill_manual(values = c("首发" = "#1E466E", "替补" = "#72BCD4")) +
        theme_academic(base_size = 8, base_family = FONT, grid = TRUE) +
        ggplot2::labs(x = NULL, y = "分钟", fill = NULL)
    },
    ortg_drtg = {
      marked <- df[df$highlight == 1, , drop = FALSE]
      ggplot2::ggplot(df, ggplot2::aes(drtg, ortg)) +
        ggplot2::geom_abline(slope = 1, intercept = 0, linewidth = 0.3, linetype = "dashed", color = "#888888") +
        ggplot2::geom_point(color = "#5A5A83", size = 2.1) +
        ggplot2::geom_point(data = marked, color = "#B1615C", size = 2.3) +
        ggplot2::geom_text(
          data = marked, ggplot2::aes(label = team),
          family = FONT, size = 2.4, hjust = 0, nudge_x = 0.4, check_overlap = TRUE
        ) +
        theme_academic(base_size = 8, base_family = FONT, grid = TRUE) +
        ggplot2::labs(x = "防守评分", y = "进攻评分")
    },
    standings = {
      df$team <- factor(df$team, levels = df$team[order(df$win_pct, df$team)])
      ggplot2::ggplot(df, ggplot2::aes(win_pct, team, color = conference)) +
        ggplot2::geom_segment(ggplot2::aes(x = 0, xend = win_pct, yend = team), linewidth = 0.4) +
        ggplot2::geom_point(size = 1.8) +
        ggplot2::scale_color_manual(values = c("东部" = "#0072B2", "西部" = "#D55E00")) +
        ggplot2::scale_x_continuous(labels = function(x) paste0(round(x * 100), "%")) +
        theme_academic(base_size = 8, base_family = FONT, grid = TRUE) +
        ggplot2::labs(x = "胜率", y = NULL, color = NULL)
    },
    player_heat = draw_heatmap(spec, df, "stat", "player", "z"),
    correlation = draw_heatmap(spec, df, "x", "y", "r"),
    stop("Unknown figure: ", spec$id, call. = FALSE)
  )
  save_pair(plot, spec$stem, width, height, spec$title %||% "", spec$subtitle %||% "", spec$caption %||% "")
}

failures <- character()
for (spec in plan$figures) {
  ok <- tryCatch({
    render_one(spec)
    message("wrote ", spec$id)
    TRUE
  }, error = function(err) {
    message("FAIL ", spec$id, ": ", conditionMessage(err))
    FALSE
  })
  if (!isTRUE(ok)) failures <- c(failures, spec$id)
}

if (!is.null(plan$cover)) {
  cover_ok <- tryCatch({
    draw_cover(plan$cover, fig_dir, dpi = DPI)
    message("wrote cover")
    TRUE
  }, error = function(err) {
    message("FAIL cover: ", conditionMessage(err))
    FALSE
  })
  if (!isTRUE(cover_ok)) failures <- c(failures, "cover")
}

if (length(failures)) {
  stop("Figures failed: ", paste(failures, collapse = ", "), call. = FALSE)
}
