import 'package:flutter/material.dart';

/// Warm Editorial palette (Arc / Notion inspired) matching `docs/design_system.md` v2.
/// Soft Night (dark) is the default on first load; Warm Paper (light) toggles cleanly.
class MirrorColors {
  // Warm Paper (Light)
  static const lightCanvas = Color(0xFFF7F4EE);
  static const lightSurface = Color(0xFFFFFDF9);
  static const lightSubtle = Color(0xFFF0EBE1);
  static const lightBorder = Color(0xFFE4DDD0);
  static const lightTextPrimary = Color(0xFF1F1C18);
  static const lightTextMuted = Color(0xFF6E665C);
  static const lightSage = Color(0xFF3D7A5A);
  static const lightTerracotta = Color(0xFFC86D3B);
  static const lightRose = Color(0xFFB84758);
  static const lightSlate = Color(0xFF4A6580);

  // Soft Night (Dark — default)
  static const darkCanvas = Color(0xFF141311);
  static const darkSurface = Color(0xFF1C1A17);
  static const darkSubtle = Color(0xFF25221E);
  static const darkBorder = Color(0xFF2F2B25);
  static const darkTextPrimary = Color(0xFFEFECE6);
  static const darkTextMuted = Color(0xFF9C9386);
  static const darkSage = Color(0xFF74B894);
  static const darkTerracotta = Color(0xFFE5986B);
  static const darkRose = Color(0xFFE07C8A);
  static const darkSlate = Color(0xFF8CA8C4);
}

ThemeData buildMirrorLightTheme() {
  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.light,
    scaffoldBackgroundColor: MirrorColors.lightCanvas,
    colorScheme: const ColorScheme.light(
      primary: MirrorColors.lightTerracotta,
      secondary: MirrorColors.lightSage,
      surface: MirrorColors.lightSurface,
      error: MirrorColors.lightRose,
      onSurface: MirrorColors.lightTextPrimary,
    ),
    cardTheme: CardThemeData(
      color: MirrorColors.lightSurface,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: MirrorColors.lightBorder, width: 1),
      ),
    ),
    dividerColor: MirrorColors.lightBorder,
  );
}

ThemeData buildMirrorDarkTheme() {
  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.dark,
    scaffoldBackgroundColor: MirrorColors.darkCanvas,
    colorScheme: const ColorScheme.dark(
      primary: MirrorColors.darkTerracotta,
      secondary: MirrorColors.darkSage,
      surface: MirrorColors.darkSurface,
      error: MirrorColors.darkRose,
      onSurface: MirrorColors.darkTextPrimary,
    ),
    cardTheme: CardThemeData(
      color: MirrorColors.darkSurface,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: MirrorColors.darkBorder, width: 1),
      ),
    ),
    dividerColor: MirrorColors.darkBorder,
  );
}
