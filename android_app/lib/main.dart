import 'package:flutter/material.dart';

import 'screens/home_screen.dart';
import 'theme/mirror_theme.dart';

void main() {
  runApp(const MirrorLoopApp());
}

class MirrorLoopApp extends StatefulWidget {
  const MirrorLoopApp({super.key});

  @override
  State<MirrorLoopApp> createState() => _MirrorLoopAppState();
}

class _MirrorLoopAppState extends State<MirrorLoopApp> {
  bool _isDark = true;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'MirrorLoop',
      debugShowCheckedModeBanner: false,
      theme: buildMirrorLightTheme(),
      darkTheme: buildMirrorDarkTheme(),
      themeMode: _isDark ? ThemeMode.dark : ThemeMode.light,
      home: MirrorHomeScreen(
        isDark: _isDark,
        onToggleTheme: () => setState(() => _isDark = !_isDark),
      ),
    );
  }
}
