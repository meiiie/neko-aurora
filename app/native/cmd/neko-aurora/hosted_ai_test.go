package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestHostedAISettings(t *testing.T) {
	t.Setenv("ZAI_API_KEY", "")
	t.Setenv("AURORA_AI_MODEL", "")
	state := t.TempDir()
	if err := loadHostedAISettings(state); err != nil || os.Getenv("ZAI_API_KEY") != "" || os.Getenv("AURORA_AI_MODEL") != "" {
		t.Fatal("a new hub must retain the application defaults")
	}
	dir := filepath.Join(state, "hub")
	if err := os.Mkdir(dir, 0o700); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(dir, "zai-api-key")
	if err := os.WriteFile(path, []byte("fixture-volume-key\r\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := loadHostedAISettings(state); err != nil || os.Getenv("ZAI_API_KEY") != "fixture-volume-key" {
		t.Fatal("the hub must load the key from its own state")
	}
	t.Setenv("ZAI_API_KEY", "fixture-env-key")
	if err := os.WriteFile(filepath.Join(dir, "ai-model"), []byte("glm-5.4\r\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := loadHostedAISettings(state); err != nil || os.Getenv("AURORA_AI_MODEL") != "glm-5.4" || os.Getenv("ZAI_API_KEY") != "fixture-env-key" {
		t.Fatal("the volume model must work with a server-provided key")
	}
	t.Setenv("AURORA_AI_MODEL", "fixture-env-model")
	if err := loadHostedAISettings(state); err != nil || os.Getenv("AURORA_AI_MODEL") != "fixture-env-model" || os.Getenv("ZAI_API_KEY") != "fixture-env-key" {
		t.Fatal("the server environment must take precedence")
	}
}
