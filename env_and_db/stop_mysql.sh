#!/bin/bash
BASE_DIR="/Users/rocky/environment/mysql"

echo "Stopping MySQL..."
$BASE_DIR/bin/mysqladmin -u root shutdown
echo "MySQL stopped."
