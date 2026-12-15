// Project-local Packwiz launcher. Build with the pinned local Go toolchain.
package main

import (
    "errors"
    "fmt"
    "os"
    "os/exec"
    "path/filepath"
)

func main() {
    exe, err := os.Executable()
    if err != nil { fmt.Fprintln(os.Stderr, "packwiz wrapper: executable path unavailable"); os.Exit(1) }
    root := filepath.Clean(filepath.Join(filepath.Dir(exe), "..", ".."))
    target := filepath.Join(root, ".tools", "bin", "packwiz.exe")
    args := []string{"--cache", filepath.Join(root, ".tools", "packwiz-cache"), "--config", filepath.Join(root, ".tools", "packwiz-config.toml")}
    args = append(args, os.Args[1:]...)
    cmd := exec.Command(target, args...)
    cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
    if err := cmd.Run(); err != nil {
        var failure *exec.ExitError
        if errors.As(err, &failure) { os.Exit(failure.ExitCode()) }
        fmt.Fprintln(os.Stderr, "packwiz wrapper: could not launch project Packwiz")
        os.Exit(1)
    }
}