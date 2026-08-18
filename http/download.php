<?php
require_once dirname(__FILE__) . '/auth.php';

$config = codo_load_config();
codo_check_token($config);

$id = isset($_GET["id"]) ? codo_sanitize_id($_GET["id"]) : "";
if ($id === "") {
    http_response_code(400);
    echo json_encode(array("status" => false, "error" => "invalid_id"));
    exit;
}

$filename = isset($_GET["file"]) ? basename($_GET["file"]) : "";
if ($filename === "") {
    http_response_code(400);
    echo json_encode(array("status" => false, "error" => "invalid_file"));
    exit;
}

$path = dirname(__FILE__) . '/uploads/' . $id . '/' . $filename;
if (!is_file($path)) {
    http_response_code(404);
    echo json_encode(array("status" => false, "error" => "not_found"));
    exit;
}

header('Content-Type: application/octet-stream');
header('Content-Length: ' . filesize($path));
header('X-Content-Type-Options: nosniff');
readfile($path);
?>