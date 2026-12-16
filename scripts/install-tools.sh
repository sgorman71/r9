# Sourced by install.sh from the kit root. Bash 3.2 compatible.
download_tools() (
    set -e
    local host digest dir answer exe=""
    case "$(uname -s)" in
        Darwin) host=darwin; digest=1820078db90bf21628d257ff052528af1c61bb48f754b3555648f5652fa35d78 ;;
        Linux) host=linux; digest=acfdcccb123a8718c46c46c059b2f621140194e5ec1ac9d81715be3d6ab6cd0a ;;
        MINGW*|MSYS*) host=win; exe=.exe; digest=2975a3eac0b19182748d64195375ad056986561d994fffbdc64332a516300bb9 ;;
        *) stop "Unsupported computer. See installation-guide.md." ;;
    esac
    [[ ! -e platform-tools ]] || stop "Incomplete platform-tools folder. Move it aside and reopen the script."
    echo "Google Platform Tools let the computer talk to your R9 over USB."
    echo "Review Google's SDK terms at https://developer.android.com/studio/terms"
    echo "Download Platform Tools 35.0.2 into $PWD/platform-tools?"
    read -r -p "If you accept the terms, type Y and press Enter, or Enter alone to cancel: " answer
    [[ $answer == Y || $answer == y ]] || stop "Download cancelled. No changes to the R9."
    for tool in curl unzip; do
        command -v "$tool" >/dev/null || stop "Missing $tool. See manual Platform Tools setup in installation-guide.md."
    done
    dir=$(mktemp -d .r9-tools-XXXXXXXX)
    # Capture the generated relative path while the local variable is in scope.
    trap "rm -rf -- '$dir'" EXIT
    echo "Downloading from Google and checking SHA-256..."
    curl -fLsS --proto '=https' --proto-redir '=https' --max-time 180 \
        "https://dl.google.com/android/repository/platform-tools_r35.0.2-$host.zip" -o "$dir/tools.zip"
    hash "$dir/tools.zip" "$digest"
    unzip -q "$dir/tools.zip" -d "$dir"
    for tool in adb fastboot; do
        [[ -f "$dir/platform-tools/$tool$exe" ]] || stop "Google archive missing $tool."
        chmod +x "$dir/platform-tools/$tool$exe"
    done
    [[ ! -e platform-tools ]] || stop "Platform Tools folder already exists."
    mv "$dir/platform-tools" platform-tools
)
find_tools() {
    local folder
    if command -v adb >/dev/null && command -v fastboot >/dev/null; then return; fi
    for folder in "${ANDROID_HOME:-}/platform-tools" "${ANDROID_SDK_ROOT:-}/platform-tools" \
        "$HOME/Library/Android/sdk/platform-tools" "$HOME/Android/Sdk/platform-tools" \
        "${LOCALAPPDATA:-$HOME/AppData/Local}/Android/Sdk/platform-tools" /opt/homebrew/bin /usr/local/bin; do
        if [[ $folder == ?:* ]] && command -v cygpath >/dev/null; then folder=$(cygpath -u "$folder"); fi
        if [[ $folder != /platform-tools && -x "$folder/adb" && -x "$folder/fastboot" ]]; then
            export PATH="$folder:$PATH"
            return
        fi
    done
    download_tools
    export PATH="$PWD/platform-tools:$PATH"
}
