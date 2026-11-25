# 編譯：只用標準函式庫，產出靜態執行檔
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod ./
COPY *.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /webhook .

# 執行：沒有 shell 的最小映像，非 root
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /webhook /webhook
ENV PORT=8081
EXPOSE 8081
ENTRYPOINT ["/webhook"]
