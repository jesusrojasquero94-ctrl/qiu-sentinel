import 'package:material_ui/material_ui.dart';

/// Colores y tipografía de QIU Sentinel, tomados del brandbook de QIU (Qiu Capital Group, C.A.).
/// Ver el manual de identidad de QIU Sentinel.
abstract final class Brand {
  // Paleta QIU (exacta del brandbook)
  static const blue = Color(0xFF4087BA); // Azul QIU
  static const amber = Color(0xFFF2A31E); // Amarillo QIU
  static const black = Color(0xFF000000);
  static const white = Color(0xFFFFFFFF);
  static const navy = Color(0xFF163049); // Azul noche del brandbook: fondo principal

  // Tonos de apoyo derivados para pantallas
  static const night = Color(0xFF0E2236); // fondo más profundo
  static const surface = Color(0xFF1C3A57); // tarjetas sobre navy
  static const surfaceHigh = Color(0xFF26496B); // superficies elevadas
  static const blueLight = Color(0xFF8CBBE0); // azul legible sobre fondos oscuros
  static const blueDeep = Color(0xFF2C6A99); // azul para texto sobre blanco
  static const mist = Color(0xFFD5E2EE); // texto secundario sobre navy
  static const steel = Color(0xFFA7BBCF); // texto terciario
  static const line = Color(0xFF2B4A69); // divisores

  // Funcionales (severidad de alertas)
  static const critical = Color(0xFFE8584F);
  static const warning = amber;
  static const ok = Color(0xFF3FB37F);
  static const info = blueLight;

  // Transparencias usadas en la interfaz (sin depender de withOpacity/withValues)
  static const white08 = Color(0x14FFFFFF);
  static const white12 = Color(0x1FFFFFFF);
  static const blue20 = Color(0x334087BA);
  static const amber16 = Color(0x29F2A31E);
  static const critical16 = Color(0x29E8584F);

  static const display = 'Montserrat'; // títulos, botones, cifras (como «Qiu»)
  static const text = 'Questrial'; // texto corrido (como «Agency»)

  static const radius = 14.0;
  static const radiusSmall = 10.0;

  static ThemeData theme() {
    const scheme = ColorScheme(
      brightness: Brightness.dark,
      primary: blue,
      onPrimary: white,
      secondary: amber,
      onSecondary: navy,
      error: critical,
      onError: white,
      surface: surface,
      onSurface: white,
    );
    final base = ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: navy,
      fontFamily: text,
    );
    return base.copyWith(
      textTheme: base.textTheme
          .apply(bodyColor: white, displayColor: white, fontFamily: text)
          .copyWith(
            displaySmall: const TextStyle(
                fontFamily: display, fontWeight: FontWeight.w700, fontSize: 34, height: 1.15, letterSpacing: -0.6),
            headlineSmall: const TextStyle(
                fontFamily: display, fontWeight: FontWeight.w600, fontSize: 26, height: 1.2, letterSpacing: -0.4),
            titleMedium: const TextStyle(fontFamily: display, fontWeight: FontWeight.w600, fontSize: 16),
            bodyMedium: const TextStyle(fontSize: 14.5, height: 1.45, color: mist),
            labelLarge: const TextStyle(fontFamily: Brand.display, fontWeight: FontWeight.w600, fontSize: 15, letterSpacing: 0.1),
          ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: night,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
        labelStyle: const TextStyle(color: steel),
        floatingLabelStyle: const TextStyle(color: blueLight),
        hintStyle: const TextStyle(color: steel),
        prefixIconColor: steel,
        suffixIconColor: steel,
        border: _border(line),
        enabledBorder: _border(line),
        focusedBorder: _border(blue, width: 1.6),
        errorBorder: _border(critical),
        focusedErrorBorder: _border(critical, width: 1.6),
        errorStyle: const TextStyle(color: critical, fontSize: 12.5),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: amber,
          foregroundColor: navy,
          disabledBackgroundColor: surfaceHigh,
          disabledForegroundColor: steel,
          minimumSize: const Size.fromHeight(54),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(radiusSmall)),
          textStyle: const TextStyle(fontFamily: display, fontWeight: FontWeight.w600, fontSize: 16),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: white,
          side: const BorderSide(color: line),
          minimumSize: const Size(0, 44),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(radiusSmall)),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(foregroundColor: blueLight, textStyle: const TextStyle(fontFamily: Brand.display, fontWeight: FontWeight.w500)),
      ),
      checkboxTheme: CheckboxThemeData(
        fillColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? blue : Colors.transparent),
        side: const BorderSide(color: steel, width: 1.4),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
      ),
      snackBarTheme: const SnackBarThemeData(
        backgroundColor: surfaceHigh,
        contentTextStyle: TextStyle(color: white, fontFamily: text),
        behavior: SnackBarBehavior.floating,
      ),
      dividerTheme: const DividerThemeData(color: line, thickness: 1, space: 1),
      progressIndicatorTheme: const ProgressIndicatorThemeData(color: amber),
    );
  }

  static OutlineInputBorder _border(Color c, {double width = 1}) => OutlineInputBorder(
        borderRadius: BorderRadius.circular(radiusSmall),
        borderSide: BorderSide(color: c, width: width),
      );
}
