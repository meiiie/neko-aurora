package aurora

import (
	"bufio"
	"context"
	"errors"
	"io"
	"os"
	"testing"
	"time"
)

func TestVaultBrowserExitReleasesPendingCommands(t *testing.T) {
	requests, toBrowser, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	defer requests.Close()
	defer toBrowser.Close()
	fromBrowser, replies, err := os.Pipe()
	if err != nil {
		t.Fatal(err)
	}
	defer fromBrowser.Close()
	defer replies.Close()

	c := &cdp{w: toBrowser, wait: map[int]chan cdpReply{}}
	go c.read(fromBrowser)
	ctx, cancel := context.WithTimeout(t.Context(), 2*time.Second)
	defer cancel()
	go func() {
		_, _ = bufio.NewReader(requests).ReadBytes(0)
		replies.Close()
	}()
	for range 2 {
		if _, err := c.call(ctx, "", "Browser.getVersion", nil); !errors.Is(err, io.ErrUnexpectedEOF) {
			t.Fatalf("expected browser disconnect, got %v", err)
		}
	}
}
