on run argv
  set inPath to POSIX file (item 1 of argv)
  set outPath to POSIX file (item 2 of argv)
  tell application id "com.apple.Keynote"
    set doc to open inPath
    export doc to file outPath as PDF with properties {PDF image quality:Best}
    close doc saving no
  end tell
end run
