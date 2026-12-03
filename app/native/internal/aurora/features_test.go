package aurora

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"nekoaurora.local/native/internal/ledger"
	"nekoaurora.local/native/internal/vault"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func getJSON(t *testing.T, url string, v any) {
	t.Helper()
	r, err := http.Get(url)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	b, _ := io.ReadAll(r.Body)
	if r.StatusCode != 200 || json.Unmarshal(b, v) != nil {
		t.Fatalf("%s: %d %s", url, r.StatusCode, b)
	}
}

func assertSearchTarget(t *testing.T, hit searchHit, messages []*Message) {
	t.Helper()
	for _, message := range messages {
		if message.ID == hit.MessageID && message.AgentID == hit.AgentID && message.Role == hit.Role {
			return
		}
	}
	t.Fatalf("search result %q has no matching %s message in %q", hit.MessageID, hit.Role, hit.AgentID)
}

func TestSearchMemoryUsageRoutes(t *testing.T) {
	svc, u, bot := liveSvc(t, "Mình đã tóm tắt bài báo về Đà Nẵng.")
	post(t, u+"/app/api/agents/"+bot+"/messages", `{"text":"Tóm tắt giúp mình bài báo này","clientNonce":"s1"}`)
	waitTask(t, svc, bot)
	var sr struct{ Hits []searchHit }
	getJSON(t, u+"/app/api/search?q=da%20nang", &sr)
	if len(sr.Hits) != 1 || sr.Hits[0].Role != "agent" || sr.Hits[0].AgentID != bot {
		t.Fatalf("%+v", sr.Hits)
	}
	getJSON(t, u+"/app/api/search?q=tom%20tat", &sr)
	if len(sr.Hits) != 2 {
		t.Fatalf("%+v", sr.Hits)
	}
	messages := svc.view().messages(bot, 200)
	for _, hit := range sr.Hits {
		assertSearchTarget(t, hit, messages)
	}
	// memory panel: add own + team, edit, delete, journal
	if r := post(t, u+"/app/api/agents/"+bot+"/memory", `{"text":"Darren thích bảng"}`); r.StatusCode != 200 {
		t.Fatal(r.StatusCode)
	}
	post(t, u+"/app/api/agents/"+bot+"/memory", `{"text":"Gọi chủ nhân là anh Darren","team":true}`)
	if r := post(t, u+"/app/api/agents/"+bot+"/memory", `{"text":"api key là sk-1"}`); r.StatusCode < 400 {
		t.Fatal("secret saved")
	}
	post(t, u+"/app/api/agents/"+bot+"/memory/0", `{"text":"Darren thích bảng ngắn"}`)
	req, _ := http.NewRequest("DELETE", u+"/app/api/agents/"+bot+"/memory/0?scope=team", nil)
	http.DefaultClient.Do(req)
	var mem struct {
		Items, Team []memItem
		Journal     []memChange
	}
	getJSON(t, u+"/app/api/agents/"+bot+"/memory", &mem)
	if len(mem.Items) != 1 || mem.Items[0].Text != "Darren thích bảng ngắn" || len(mem.Team) != 0 || len(mem.Journal) < 4 {
		t.Fatalf("%+v", mem)
	}
	var us struct {
		Total usageSum
		Kinds []usageSum
		Names map[string]string
	}
	getJSON(t, u+"/app/api/usage?range=1", &us)
	if us.Total.Calls < 1 || us.Total.Tokens == 0 || !strings.Contains(us.Names[bot], "") {
		t.Fatalf("%+v", us)
	}
}

func waitGroup(svc *Service, id string) {
	for i := 0; i < 400; i++ {
		busy := false
		for _, w := range svc.view().byConv[id] {
			busy = busy || active(w)
		}
		if !busy {
			return
		}
		time.Sleep(20 * time.Millisecond)
	}
}

func TestGroupRoutingAndHandoff(t *testing.T) {
	svc, u, _ := liveSvc(t, "Việc phân tích để Davin làm.\nHANDOFF: {\"to\":\"bot-davin\",\"text\":\"Phân tích file doanh thu\"}", "Đã phân tích xong.", "[PASS]")
	main, ok1 := svc.view().bot(mainBotID)
	other, ok2 := svc.view().bot("bot-davin")
	if !ok1 || !ok2 {
		t.Skip("default bots differ")
	}
	r := post(t, u+"/app/api/groups", `{"name":"Đội","bots":["`+main.ID+`","`+other.ID+`"]}`)
	var g Agent
	json.NewDecoder(r.Body).Decode(&g)
	post(t, u+"/app/api/agents/"+g.ID+"/messages", `{"text":"Ai phân tích doanh thu giúp mình?","clientNonce":"g1"}`)
	waitGroup(svc, g.ID)
	time.Sleep(100 * time.Millisecond)
	waitGroup(svc, g.ID)
	msgs := svc.decorate(svc.view().groupMessages(g.ID, 0))
	for _, query := range []string{"Ai phân tích doanh thu", "phân tích xong"} {
		found := false
		for _, hit := range svc.view().search(query, 40) {
			if hit.AgentID == g.ID {
				assertSearchTarget(t, hit, msgs)
				found = true
			}
		}
		if !found {
			t.Fatalf("no group search result for %q", query)
		}
	}
	var users, peers, fromMain, fromOther int
	for _, m := range msgs {
		switch {
		case m.Role == "user":
			users++
		case m.Role == "peer":
			peers++
			if m.Origin != "agent" || m.From != main.ID || m.FromName == "" || m.PeerMessageID == "" || !strings.Contains(m.Text, "Phân tích file doanh thu") {
				t.Fatalf("handoff lost peer provenance: %+v", m)
			}
		case m.From == main.ID && m.Role == "agent":
			fromMain++
		case m.From == other.ID && m.Role == "agent":
			fromOther++
			if !strings.Contains(m.Text, "phân tích xong") {
				t.Fatal(m.Text)
			}
		}
	}
	for _, m := range msgs {
		t.Logf("%s %s %q", m.Role, m.From, m.Text)
	}
	if users != 1 || peers != 1 || fromMain != 1 || fromOther != 1 {
		t.Fatalf("users=%d peers=%d main=%d other=%d", users, peers, fromMain, fromOther)
	}
	// a direct @mention skips the router
	c := svc.view().channels[g.ID]
	if ids := svc.view().recipients(c, "@"+displayName(other)+" làm tiếp"); len(ids) != 1 || ids[0] != other.ID {
		t.Fatal(ids)
	}
	if ids := svc.view().recipients(c, "@mọi người ơi"); len(ids) != 2 {
		t.Fatal(ids)
	}
	// plural address without @, and two members named plainly, reach everyone named
	for _, txt := range []string{"Hai bạn chào mình một câu ngắn nhé", "Mỗi bạn giới thiệu ngắn một câu", "cả nhóm góp ý giúp", displayName(main) + " và " + displayName(other) + " cùng xem nhé"} {
		if ids := svc.view().recipients(c, txt); len(ids) != 2 {
			t.Fatal(txt, ids)
		}
	}
	// talking about one member, or a phrase only inside a word, stays with the router
	for _, txt := range []string{"Ai phân tích doanh thu giúp mình?", "nhờ " + displayName(other) + " xem file"} {
		if ids := svc.view().recipients(c, txt); len(ids) != 1 {
			t.Fatal(txt, ids)
		}
	}
}

func TestStreamMasksSecretsAndGroupMemory(t *testing.T) {
	var body string
	fa := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := io.ReadAll(r.Body)
		body = string(b)
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"content\":\"ok\"}}]}\n\ndata: [DONE]\n\n")
	}))
	defer fa.Close()
	t.Setenv("ZAI_API_KEY", "k")
	t.Setenv("AURORA_AI_BASE_URL", fa.URL)
	svc, _ := newSvc(t)
	if _, err := svc.V.Set(vault.Meta{Name: "SMTP_PASSWORD", Kind: "password"}, "hunter2-very-secret"); err != nil {
		t.Fatal(err)
	}
	svc.stream(context.Background(), "b", "chat", []ChatMsg{{"user", "mật khẩu là hunter2-very-secret nhé"}}, func(string) {})
	if strings.Contains(body, "hunter2") || !strings.Contains(body, "SMTP_PASSWORD") {
		t.Fatal(body)
	}
	// group memory: MEMORY in a group chat lands in the group's memory
	w := ledger.Work{BotID: "bot-meiiie", ConversationID: "channel-x", RequestID: "r"}
	svc.rememberD(w, directives{Memory: "Nhóm chốt ra mắt ngày 1/11"})
	if l := svc.Mem.List("channel-x"); len(l) != 1 || len(svc.Mem.List("bot-meiiie")) != 0 {
		t.Fatal(l)
	}
	if !strings.Contains(groupMemPrompt(svc.Mem.List("channel-x")), "1/11") {
		t.Fatal("group memory prompt")
	}
}
