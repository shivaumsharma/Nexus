FROM golang:1.23-alpine AS builder
WORKDIR /src
COPY go.mod *.go ./
RUN CGO_ENABLED=0 go build -trimpath -o /import-validator .

FROM alpine:3.21
RUN adduser -D appuser
USER appuser
COPY --from=builder /import-validator /usr/local/bin/import-validator
EXPOSE 8081
CMD ["import-validator"]
