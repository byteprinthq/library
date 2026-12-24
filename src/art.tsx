import { memo } from 'react';
import type { Group } from './api';
import { games, varied } from './scenes';

/* A picture for a game: its own scene when it has one, else one grown from its name. */
export const Art = memo(function Art({ game, group, className = '' }: { game: string; group: Group; className?: string }) {
    const { sky, shapes } = games[game]?.() ?? varied(game, group);
    return (
        <svg aria-hidden viewBox='0 0 320 120' preserveAspectRatio='xMidYMid slice' className={`librx-art librx-art-${game} ${className}`}>
            <path d='M0 0h320v120H0z' fill={sky} />
            {shapes.map(([d, fill, opacity], i) => (
                <path key={i} d={d} fill={fill} opacity={opacity} />
            ))}
        </svg>
    );
});
