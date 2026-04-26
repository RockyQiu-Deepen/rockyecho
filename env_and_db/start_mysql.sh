#!/bin/bash
BASE_DIR="/Users/rocky/environment/mysql"

echo "Starting MySQL..."
$BASE_DIR/bin/mysqld --basedir=$BASE_DIR --datadir=$BASE_DIR/data --user=$(whoami) &
echo "MySQL started."
