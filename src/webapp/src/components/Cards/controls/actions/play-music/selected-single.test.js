import React from 'react';
import { render, screen } from '@testing-library/react';

import SelectedSingle from './selected-single';
import request from '../../../../../utils/request';

// Use a factory: loading the real module opens a socket connection
jest.mock('../../../../../utils/request', () => ({
  __esModule: true,
  default: jest.fn(),
}));
jest.mock('react-i18next', () => ({
  useTranslation: () => ({ t: (key) => key }),
}));

const errorText = 'cards.controls.actions.play-music.loading-song-error';

describe('SelectedSingle', () => {
  it('shows the song when it exists', async () => {
    request.mockResolvedValue({
      result: [{ artist: 'Artist', title: 'Title', duration: '60', file: 'a.mp3' }],
    });

    render(<SelectedSingle values={['a.mp3']} />);

    expect(await screen.findByText('Title')).toBeInTheDocument();
    expect(screen.queryByText(errorText)).not.toBeInTheDocument();
  });

  it('shows an error instead of crashing when the song no longer exists', async () => {
    request.mockResolvedValue({ result: [] });

    render(<SelectedSingle values={['gone.mp3']} />);

    expect(await screen.findByText(errorText)).toBeInTheDocument();
  });
});
