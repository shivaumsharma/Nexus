package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func send(method, path, body string) *httptest.ResponseRecorder {
	recorder := httptest.NewRecorder()
	newHandler().ServeHTTP(recorder, httptest.NewRequest(method, path, strings.NewReader(body)))
	return recorder
}

func TestValidateEndpoint(t *testing.T) {
	response := send("POST", "/validate", `{
		"node_types": ["service"], "dependency_types": ["uses"],
		"nodes": [{"id": "a", "name": "A", "node_type": "service"}],
		"edges": [{"source_id": "a", "target_id": "b", "dependency_type": "uses", "weight": 1}]
	}`)
	if response.Code != http.StatusOK {
		t.Fatalf("status %d", response.Code)
	}
	var report Report
	if err := json.Unmarshal(response.Body.Bytes(), &report); err != nil {
		t.Fatal(err)
	}
	if report.Valid || report.Problems[0].Path != "edges[0].target_id" {
		t.Fatalf("got %+v", report)
	}
}

func TestBadRequests(t *testing.T) {
	cases := []struct {
		name, method, body string
		want               int
	}{
		{"empty body", "POST", "", http.StatusBadRequest},
		{"broken JSON", "POST", `{"nodes": [`, http.StatusBadRequest},
		{"wrong type", "POST", `{"nodes": "many"}`, http.StatusBadRequest},
		{"wrong method", "GET", "", http.StatusMethodNotAllowed},
		{"too large", "POST", `{"nodes": "` + strings.Repeat("a", maxBodyBytes) + `"}`, http.StatusRequestEntityTooLarge},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			if got := send(tc.method, "/validate", tc.body).Code; got != tc.want {
				t.Fatalf("want %d, got %d", tc.want, got)
			}
		})
	}
}

func TestHealth(t *testing.T) {
	if got := send("GET", "/health", "").Code; got != http.StatusOK {
		t.Fatalf("status %d", got)
	}
}
