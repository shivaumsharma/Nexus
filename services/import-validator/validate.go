package main

import (
	"fmt"
	"slices"
	"strings"
	"unicode/utf8"
)

const (
	maxNameLength = 255 // same as the database columns
	maxReported   = 100
)

type Node struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	NodeType string `json:"node_type"`
}

type Edge struct {
	SourceID       string  `json:"source_id"`
	TargetID       string  `json:"target_id"`
	DependencyType string  `json:"dependency_type"`
	Weight         float64 `json:"weight"`
}

// Request carries the allowed types with it, so they are defined only in the Python app.
type Request struct {
	NodeTypes       []string `json:"node_types"`
	DependencyTypes []string `json:"dependency_types"`
	Nodes           []Node   `json:"nodes"`
	Edges           []Edge   `json:"edges"`
}

type Problem struct {
	Path    string `json:"path"`
	Message string `json:"message"`
}

// Report lists the first maxReported problems. TotalProblems counts all of them.
type Report struct {
	Valid         bool      `json:"valid"`
	Problems      []Problem `json:"problems"`
	TotalProblems int       `json:"total_problems"`
}

func (r *Report) add(path, format string, args ...any) {
	r.TotalProblems++
	if len(r.Problems) < maxReported {
		r.Problems = append(r.Problems, Problem{path, fmt.Sprintf(format, args...)})
	}
}

// Validate checks the whole import and reports every problem, not only the first.
func Validate(req Request) Report {
	report := Report{Problems: []Problem{}}

	firstSeen := make(map[string]int, len(req.Nodes))
	for i, n := range req.Nodes {
		path := fmt.Sprintf("nodes[%d]", i)
		checkText(&report, path+".id", n.ID)
		checkText(&report, path+".name", n.Name)
		if !slices.Contains(req.NodeTypes, n.NodeType) {
			report.add(path+".node_type", "unknown node type %q", n.NodeType)
		}
		if first, ok := firstSeen[n.ID]; ok {
			report.add(path+".id", "node %q is already defined at nodes[%d]", n.ID, first)
		} else {
			firstSeen[n.ID] = i
		}
	}

	type edgeKey struct{ source, target, kind string }
	seenEdges := make(map[edgeKey]int, len(req.Edges))
	for i, e := range req.Edges {
		path := fmt.Sprintf("edges[%d]", i)
		if _, ok := firstSeen[e.SourceID]; !ok {
			report.add(path+".source_id", "node %q is not in this import", e.SourceID)
		}
		if _, ok := firstSeen[e.TargetID]; !ok {
			report.add(path+".target_id", "node %q is not in this import", e.TargetID)
		}
		if e.SourceID == e.TargetID {
			report.add(path, "a node cannot depend on itself")
		}
		if !slices.Contains(req.DependencyTypes, e.DependencyType) {
			report.add(path+".dependency_type", "unknown dependency type %q", e.DependencyType)
		}
		if e.Weight <= 0 {
			report.add(path+".weight", "weight must be greater than zero")
		}
		key := edgeKey{e.SourceID, e.TargetID, e.DependencyType}
		if first, ok := seenEdges[key]; ok {
			report.add(path, "same edge as edges[%d]", first)
		} else {
			seenEdges[key] = i
		}
	}

	report.Valid = report.TotalProblems == 0
	return report
}

func checkText(report *Report, path, value string) {
	switch {
	case strings.TrimSpace(value) == "":
		report.add(path, "must not be empty")
	case utf8.RuneCountInString(value) > maxNameLength:
		report.add(path, "must be at most %d characters", maxNameLength)
	case strings.ContainsRune(value, 0):
		report.add(path, "must not contain a null character")
	}
}
