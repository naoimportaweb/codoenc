<?php
require_once dirname(__FILE__) . '/auth.php';

$config = codo_load_config();
codo_check_token($config);

codo_json_ok();
?>