import asyncio
import sys
try:
    import asyncssh
except ImportError:
    print("Error: The 'asyncssh' library is required. Run: python -m pip install asyncssh")
    sys.exit(1)

GATEWAY_HOST = '0.0.0.0'
GATEWAY_PORT = 6502
BBS_HOST = '127.0.0.1'
BBS_SSH_PORT = 2222
EOL = b'\x9b'
CLEAR_SCREEN = b'\x7d'

async def pipe_streams(reader, writer):
    try:
        while not reader.at_eof():
            data = await reader.read(4096)
            if not data: break
            writer.write(data)
            await writer.drain()
    except (ConnectionResetError, BrokenPipeError, asyncio.IncompleteReadError):
        pass

async def handle_local_connection(local_reader, local_writer):
    peername = local_writer.get_extra_info('peername')
    print(f"-> FujiNet/Atari connected from: {peername}")
    ssh_conn = None
    try:
        local_writer.write(CLEAR_SCREEN + b"Secure SSH Gateway for FujiNet" + EOL)
        await local_writer.drain()
        
        local_writer.write(b"Username: ")
        await local_writer.drain()
        username = (await local_reader.readline()).decode('ascii').strip()

        local_writer.write(b"Password: ")
        await local_writer.drain()
        password = (await local_reader.readline()).decode('ascii').strip()

        if not username or not password: return

        local_writer.write(b"Connecting to main BBS via SSH..." + EOL)
        await local_writer.drain()

        ssh_conn = await asyncssh.connect(
            BBS_HOST, port=BBS_SSH_PORT, username=username, password=password, known_hosts=None
        )
        print(f"-> SSH link successful for {username} from {peername}.")
        
        chan, session = await ssh_conn.create_session(asyncssh.SSHClientSession, term_type='ansi', term_size=(40, 24))
        
        await asyncio.gather(
            pipe_streams(local_reader, chan),
            pipe_streams(chan, local_writer)
        )
    except Exception as e:
        print(f"!!! An error occurred in gateway: {e}")
    finally:
        if ssh_conn: ssh_conn.close()
        local_writer.close()
        await local_writer.wait_closed()
        print(f"-> FujiNet/Atari connection from {peername} ended.")

async def main():
    server = await asyncio.start_server(handle_local_connection, GATEWAY_HOST, GATEWAY_PORT)
    addr = server.sockets[0].getsockname()
    print(f"FujiNet Gateway listening on {addr[0]}:{addr[1]}")
    await server.serve_forever()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGateway shut down.")