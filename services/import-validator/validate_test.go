package main

import (
	"fmt"
	"slices"
	"strings"
	"testing"
)

func validRequest() Request {
	return Request{
		NodeTypes:       []string{"service", "database"},
		DependencyTypes: []string{"uses", "depends_on"},
		Nodes: []Node{
			{ID: "api", Name: "API", NodeType: "service"},
			{ID: "db", Name: "DB", NodeType: "database"},
		},
		Edges: []Edge{{SourceID: "api", TargetID: "db", DependencyType: "uses", Weight: 1}},
	}
}

func TestValidImport(t *testing.T) {
	report := Validate(validRequest())
	if !report.Valid || report.TotalProblems != 0 || report.Problems == nil {
		t.Fatalf("want a valid report with an empty problem list, got %+v", report)
	}
}

func TestEachRule(t *testing.T) {
	cases := []struct {
		name   string
		change func(*Request)
		want   []string // problem paths
	}{
		{"blank id", func(r *Request) { r.Nodes = append(r.Nodes, Node{" ", "x", "service"}) }, []string{"nodes[2].id"}},
		{"blank name", func(r *Request) { r.Nodes[0].Name = "" }, []string{"nodes[0].name"}},
		{"long name", func(r *Request) { r.Nodes[0].Name = strings.Repeat("a", 256) }, []string{"nodes[0].name"}},
		{"null character", func(r *Request) { r.Nodes[0].Name = "a\x00b" }, []string{"nodes[0].name"}},
		{"unknown node type", func(r *Request) { r.Nodes[0].NodeType = "toaster" }, []string{"nodes[0].node_type"}},
		{"duplicate node", func(r *Request) { r.Nodes = append(r.Nodes, r.Nodes[0]) }, []string{"nodes[2].id"}},
		{"missing source", func(r *Request) { r.Edges[0].SourceID = "ghost" }, []string{"edges[0].source_id"}},
		{"missing target", func(r *Request) { r.Edges[0].TargetID = "ghost" }, []string{"edges[0].target_id"}},
		{"self loop", func(r *Request) { r.Edges[0].TargetID = "api" }, []string{"edges[0]"}},
		{"unknown dependency type", func(r *Request) { r.Edges[0].DependencyType = "likes" }, []string{"edges[0].dependency_type"}},
		{"zero weight", func(r *Request) { r.Edges[0].Weight = 0 }, []string{"edges[0].weight"}},
		{"duplicate edge", func(r *Request) { r.Edges = append(r.Edges, r.Edges[0]) }, []string{"edges[1]"}},
		{"several at once", func(r *Request) {
			r.Nodes[1].NodeType = "toaster"
			r.Edges[0].Weight = -1
		}, []string{"nodes[1].node_type", "edges[0].weight"}},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			req := validRequest()
			tc.change(&req)
			report := Validate(req)
			var got []string
			for _, p := range report.Problems {
				got = append(got, p.Path)
			}
			if report.Valid || !slices.Equal(got, tc.want) {
				t.Fatalf("want problems at %v, got %+v", tc.want, report)
			}
		})
	}
}

func TestAllowed(t *testing.T) {
	req := validRequest()
	req.Nodes[0].Name = strings.Repeat("é", 255) // counted in characters, not bytes
	req.Edges = append(req.Edges,
		Edge{"api", "db", "depends_on", 1}, // same nodes, other type
		Edge{"db", "api", "uses", 1},       // the reverse direction
	)
	if report := Validate(req); !report.Valid {
		t.Fatalf("want valid, got %+v", report)
	}
}

func TestProblemListIsCapped(t *testing.T) {
	req := validRequest()
	for i := range 500 {
		req.Nodes = append(req.Nodes, Node{fmt.Sprint(i), "x", "toaster"})
	}
	report := Validate(req)
	if len(report.Problems) != maxReported || report.TotalProblems != 500 {
		t.Fatalf("got %d listed of %d", len(report.Problems), report.TotalProblems)
	}
}
