# Readable crash stack traces (upload mapping.txt to Play Console for deobfuscation).
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile

# WebView JS bridge: methods are looked up by name from JavaScript, so they must keep their names.
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
