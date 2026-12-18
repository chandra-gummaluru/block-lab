"""The smallest useful mod. Copy this folder to start your own."""


def setup(api):
    # A block with plain colour textures (the browser draws them).
    api.blocks.define('marker', display='Marker Block', texture={'top': '#f2c14e', 'side': '#e07a3c'}, hardness=0.5)
    # Four marker blocks from one plank and one cobblestone, in any arrangement.
    api.recipes.add(('marker', 4), shapeless=['planks', 'cobblestone'])

    @api.command('hello', 'Say hello (and count how many times)')
    def hello(args, ctx):
        api.data['count'] = api.data.get('count', 0) + 1   # api.data is saved with the world
        return f'Hello, {ctx.player.name}! (said {api.data["count"]} times in this world)'

    @api.on('player_join')
    def greet(player):
        api.chat(f'Hello mod says hi to {player.name}. Try /hello', to=player)
