<?php
require_once dirname(__FILE__) . '/auth.php';

$config = codo_load_config();
codo_check_token($config);

$uploaddir = dirname(__FILE__) . '/uploads/';

if (!file_exists($uploaddir)) {
    mkdir($uploaddir, 0755, true);
}

$id = isset($_GET["id"]) ? codo_sanitize_id($_GET["id"]) : "";
if ($id === "") {
    http_response_code(400);
    echo json_encode(array("status" => false, "error" => "invalid_id"));
    exit;
}

$uploaddirworkspace = $uploaddir . $id . '/';
if (!file_exists($uploaddirworkspace)) {
    mkdir($uploaddirworkspace, 0755, true);
}

if (!isset($_FILES['userfile']) || $_FILES['userfile']['error'] !== UPLOAD_ERR_OK) {
    http_response_code(400);
    echo json_encode(array("status" => false, "error" => "upload_failed"));
    exit;
}

$max_mb = isset($config["max_upload_mb"]) ? intval($config["max_upload_mb"]) : 1024;
if ($_FILES['userfile']['size'] > $max_mb * 1024 * 1024) {
    http_response_code(413);
    echo json_encode(array("status" => false, "error" => "file_too_large"));
    exit;
}

$uploadfile = $uploaddirworkspace . basename($_FILES['userfile']['name']);

if (move_uploaded_file($_FILES['userfile']['tmp_name'], $uploadfile)) {
    codo_json_ok();
} else {
    http_response_code(500);
    echo json_encode(array("status" => false));
}
?>