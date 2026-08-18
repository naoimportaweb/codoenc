<?php

function codo_load_config($dir = null) {
    if ($dir === null) {
        $dir = dirname(__FILE__);
    }
    $filename = $dir . '/data/config.json';
    if (!file_exists($filename)) {
        http_response_code(500);
        echo json_encode(array("status" => false, "error" => "config_missing"));
        exit;
    }
    $config = json_decode(file_get_contents($filename), true);
    if ($config === null) {
        http_response_code(500);
        echo json_encode(array("status" => false, "error" => "config_invalid"));
        exit;
    }
    return $config;
}

function codo_obtain_token() {
    if (isset($_POST["token"]) && is_string($_POST["token"])) {
        return $_POST["token"];
    }
    $headers = function_exists('getallheaders') ? getallheaders() : array();
    foreach ($headers as $key => $value) {
        if (strtolower($key) === "x-codo-token" && is_string($value)) {
            return $value;
        }
    }
    if (isset($_GET["token"]) && is_string($_GET["token"])) {
        return $_GET["token"];
    }
    return "";
}

function codo_check_token($config) {
    $expected = isset($config["token"]) ? $config["token"] : "";
    if ($expected === "") {
        http_response_code(500);
        echo json_encode(array("status" => false, "error" => "token_not_configured"));
        exit;
    }
    $given = codo_obtain_token();
    if (!is_string($given) || !hash_equals($expected, $given)) {
        http_response_code(403);
        echo json_encode(array("status" => false, "error" => "invalid_token"));
        exit;
    }
}

function codo_sanitize_id($id) {
    if (!is_string($id)) {
        return "";
    }
    if (preg_match('/^[A-Za-z0-9_-]+$/', $id) !== 1) {
        return "";
    }
    return $id;
}

function codo_json_ok($extra = array()) {
    header('Content-Type: application/json');
    echo json_encode(array_merge(array("status" => true), $extra));
}